"""BiliWatcher 的存取层（StoreMixin）：配置读写、记忆库、草稿、待处理队列。

这个文件不会被 import，而是由 bili_plugin.py 用 exec 执行进同一命名空间 ——
AstrBot 按 handler.__module__ 绑定插件，类必须定义在入口模块里。

方法体逐字从原 bili_plugin.py 搬来，未改逻辑。
"""
from __future__ import annotations


class StoreMixin:
    def _load_cfg(self) -> dict:
        if self.cfg_path.exists():
            try:
                self.cfg = {**_default_config(), **json.loads(self.cfg_path.read_text(encoding="utf-8-sig"))}
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[bili] 配置读取失败，用默认值: {exc}")
                self.cfg = _default_config()
        else:
            self.cfg = _default_config()
            self._save_cfg()
        return self.cfg
    def _save_cfg(self) -> None:
        self.cfg_path.parent.mkdir(parents=True, exist_ok=True)
        self.cfg_path.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    def _mem_db(self) -> Path:
        # BILI_ROOT 是定义时算好的（bili/），父目录才是 DaFeiYu
        return BILI_ROOT.parent / "self" / "memory" / "memory.db"
    def _mem_event(self, kind: str, text: str) -> None:
        try:
            import sqlite3

            db = self._mem_db()
            if not db.exists():
                return
            with sqlite3.connect(db, timeout=10) as conn:
                conn.execute("INSERT INTO events(ts, kind, text) VALUES (?,?,?)",
                             (time.time(), kind, text[:500]))
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 写记忆失败: {exc}")
    def _mem_day(self, day: str, text: str, stats: dict | None = None) -> None:
        """写某一天的汇总（memory 插件的 days 表）。原始事件滚掉之后，她靠这条记得那天。"""
        try:
            import sqlite3

            db = self._mem_db()
            if not db.exists() or not (day and text):
                return
            with sqlite3.connect(db, timeout=10) as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS days (day TEXT PRIMARY KEY,"
                    " text TEXT NOT NULL, stats TEXT NOT NULL DEFAULT '{}', ts REAL NOT NULL)")
                conn.execute(
                    "INSERT INTO days(day, text, stats, ts) VALUES (?,?,?,?)"
                    " ON CONFLICT(day) DO UPDATE SET text=excluded.text,"
                    " stats=excluded.stats, ts=excluded.ts",
                    (day, text[:600], json.dumps(stats or {}, ensure_ascii=False), time.time()))
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 写日汇总失败: {exc}")
    def _mem_recent(self, limit: int = 8) -> list[str]:
        try:
            import sqlite3

            db = self._mem_db()
            if not db.exists():
                return []
            with sqlite3.connect(db, timeout=10) as conn:
                rows = conn.execute(
                    "SELECT text FROM events WHERE kind='bili' ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            return [r[0] for r in rows]
        except Exception:  # noqa: BLE001
            return []
    def _mem_facts(self, limit: int = 10) -> list[str]:
        try:
            import sqlite3

            db = self._mem_db()
            if not db.exists():
                return []
            with sqlite3.connect(db, timeout=10) as conn:
                rows = conn.execute("SELECT text FROM facts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [r[0] for r in rows]
        except Exception:  # noqa: BLE001
            return []
    def _note(self, text: str) -> None:
        """往今天的本子里写一段。"""
        if notes is None:
            return
        try:
            notes.append(text)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 写笔记失败: {exc}")
    def _save_draft(self, text: str, bvid: str = "") -> None:
        """只读模式下的草稿：存进 memory.db，用 /草稿 看。"""
        import sqlite3

        db = self._mem_db()
        if not db.exists():
            return
        try:
            with sqlite3.connect(db, timeout=10) as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS drafts (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                    " ts REAL NOT NULL, bvid TEXT NOT NULL DEFAULT '', text TEXT NOT NULL,"
                    " hits TEXT NOT NULL DEFAULT '')")
                hits = "；".join(bili_style.check(text) if bili_style else [])
                conn.execute("INSERT INTO drafts(ts, bvid, text, hits) VALUES (?,?,?,?)",
                             (time.time(), bvid, text[:400], hits[:200]))
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 存草稿失败: {exc}")
    def _mem_fact(self, text: str, kind: str = "learn") -> bool:
        try:
            import sqlite3

            text = (text or "").strip()[:200]
            if len(text) < 4:
                return False
            db = self._mem_db()
            if not db.exists():
                return False
            with sqlite3.connect(db, timeout=10) as conn:
                conn.execute("CREATE TABLE IF NOT EXISTS facts (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                             " ts REAL NOT NULL, kind TEXT NOT NULL DEFAULT 'chat', text TEXT NOT NULL)")
                if conn.execute("SELECT 1 FROM facts WHERE text=?", (text,)).fetchone():
                    return False
                conn.execute("INSERT INTO facts(ts, kind, text) VALUES (?,?,?)",
                             (time.time(), kind, text))
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 写事实失败: {exc}")
            return False
    def _pending_db(self):
        import sqlite3

        db = self._mem_db()
        conn = sqlite3.connect(db, timeout=10)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS pending (id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " ts REAL NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL, text TEXT NOT NULL,"
            " status TEXT NOT NULL DEFAULT 'wait')"
        )
        return conn
    def _add_pending(self, kind: str, payload: dict, text: str) -> int:
        conn = self._pending_db()
        try:
            cur = conn.execute(
                "INSERT INTO pending(ts, kind, payload, text) VALUES (?,?,?,?)",
                (time.time(), kind, json.dumps(payload, ensure_ascii=False), text),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            conn.close()
    def _list_pending(self) -> list[dict]:
        conn = self._pending_db()
        try:
            rows = conn.execute(
                "SELECT id, kind, payload, text FROM pending WHERE status='wait' ORDER BY id"
            ).fetchall()
            return [{"id": r[0], "kind": r[1], "payload": json.loads(r[2]), "text": r[3]} for r in rows]
        finally:
            conn.close()
    def _set_pending(self, pid: int, status: str) -> bool:
        conn = self._pending_db()
        try:
            cur = conn.execute("UPDATE pending SET status=? WHERE id=? AND status='wait'", (status, pid))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()
