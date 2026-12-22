"""长期记忆：把日子记下来，几年之后也还在。

存三样东西（SQLite，`data/plugin_data/dafeiyu_memory/memory.db`）：
- events：发生过的事（谁说了什么、在B站看了什么、发了什么评论），保留最近 120 天；
- days：一天一条的汇总（那天的日记正文 + 数据），**永久保留**——原始事件滚掉之后靠它回忆；
- facts：从事件里提炼出来的长期事实（"他喜欢鸣潮""他在部署一个QQ机器人"），永久保留。

每次请求前，挑若干条 facts + 最近几条 events + （问到某天时的）day 记录塞进 system prompt，所以：
- 重启 AstrBot、/reset 清上下文，记忆都还在；
- 别的插件（比如 dafeiyu_bili）也能往 events / days 里写，她聊天时会想起来。

命令：/记忆、/记住 <内容>、/忘记 <编号>
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star
from astrbot.core.utils.astrbot_path import get_astrbot_data_path

# 心情模块（qq/scripts/mood.py）
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
try:
    import mood  # noqa: E402
except Exception as _exc:  # noqa: BLE001
    mood = None
    logger.warning(f"[memory] 心情模块不可用: {_exc}")

MOOD_JUDGE_SYSTEM = "你是情绪判断器，只输出一行 JSON，不要解释。"

FACT_LIMIT = 24          # 兼容旧常量（现在注入走召回排序）
EVENT_RECENT = 6         # 最近事件条数
SUMMARIZE_EVERY = 20     # 每 N 条用户消息提炼一次
MAX_EVENTS = 20000       # 安全上限，防止哪天写飞；正常滚动靠 RAW_KEEP_DAYS
RAW_KEEP_DAYS = 120      # 原始事件留 120 天；更早的只剩 days（日汇总，永久）

# ---- 记忆鲜活度（P0：会淡忘的记忆）----
FACT_HALF_LIFE_DAYS = 30.0   # 事实鲜活度半衰期：30 天掉一半
KNOW_HALF_LIFE_DAYS = 60.0   # 知识衰减慢一点
FACT_INJECT_LIMIT = 8        # 一次最多注入几条事实
FACT_INJECT_CHARS = 800      # 注入总字数上限
FACT_PINNED_KINDS = ("self", "persona", "rule", "约定")

SUMMARIZE_SYSTEM = (
    "你是记忆整理器。从对话片段里提炼出关于「对方」的、长期有用的信息"
    "（喜好、身份、正在做的事、约定、重要经历）。"
    "每条一行，最多 5 行，每行 30 字以内，不要编号、不要解释；没有新信息就输出空。"
)


class Memory(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}
        self.db_path = Path(__file__).resolve().parents[5] / "self" / "memory" / "memory.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._pending_msgs = 0
        self._task: asyncio.Task | None = None
        self._reviews_today = 0
        self._review_date = ""
        self._last_mood_judge = 0.0

    # ---------- 心情（P1） ----------
    TONE_WORDS = {
        "sarcastic": "嘲讽", "coquettish": "撒娇", "tired": "疲惫",
        "excited": "兴奋", "gentle": "温柔", "annoyed": "不耐烦",
        "serious": "认真", "calm": "平静",
    }

    def _recent_tone(self, minutes: int = 60) -> str:
        """最近一句语音是什么语气（由 dafeiyu_voice 写进 tone_log）。"""
        try:
            import sqlite3

            since = time.time() - minutes * 60
            with sqlite3.connect(self.db_path, timeout=10) as conn:
                row = conn.execute(
                    "SELECT tone FROM tone_log WHERE ts >= ? ORDER BY id DESC LIMIT 1",
                    (since,)).fetchone()
            return self.TONE_WORDS.get((row[0] if row else "") or "", "")
        except Exception:  # noqa: BLE001
            return ""

    def _mood_hint(self) -> str:
        if mood is None:
            return ""
        try:
            line = mood.hint(self.db_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 读心情失败: {exc}")
            line = ""
        tone = self._recent_tone()
        if tone and tone != "平静":
            extra = f"（刚才那句话说得有点{tone}）"
            line = (line + extra) if line else f"【此刻的心情】{extra}"
        return line

    def _mood_state(self) -> dict:
        if mood is None:
            return {"value": 70.0, "emotions": {}, "reason": ""}
        return mood.get_state(self.db_path)

    async def _judge_mood(self, user_text: str, reply_text: str) -> None:
        """每轮聊完，用一次很短的调用判断心情往哪走；没把握就不记。"""
        if mood is None or not self.config.get("mood_enabled", True):
            return
        now = time.time()
        if now - self._last_mood_judge < 20:      # 多轮连发时别每句都判
            return
        self._last_mood_judge = now
        provider = self.context.get_using_provider()
        if not provider or not reply_text:
            return
        try:
            resp = await provider.text_chat(
                prompt=(
                    f"对方说：{user_text[:300]}\n"
                    f"你回：{reply_text[:400]}\n\n"
                    "判断这一轮你的心情往哪走，只输出一行 JSON：\n"
                    '{"delta": -10到10的整数, "emotions": {"开心": -8到8, "踏实": 0, '
                    '"甜蜜": 0, "心疼": 0, "担心": 0, "难过": 0, "吃醋": 0}, '
                    '"reason": "不超过20字", "confidence": 0到1}\n'
                    "规矩：心情下降只能因为心疼、担心或你自己难过；对方惹你生气不算下降。"
                    "没有明显变化就把 delta 和 emotions 都写 0。"
                ),
                system_prompt=MOOD_JUDGE_SYSTEM,
            )
            raw = (resp.completion_text or "").strip()
            m = re.search(r"\{[\s\S]*\}", raw)
            data = json.loads(m.group(0)) if m else {}
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 心情判断失败: {exc}")
            return
        delta = float(data.get("delta") or 0)
        emotions = data.get("emotions") or {}
        conf = float(data.get("confidence") or 0)
        if conf < 0.6:
            logger.info(f"[memory] 心情判断置信度低（{conf:.2f}），只留痕不进嘴")
            return
        if abs(delta) < 0.5 and not any(abs(float(v or 0)) >= 1 for v in emotions.values()):
            return
        try:
            st = await asyncio.to_thread(mood.apply, self.db_path, delta, emotions,
                                         str(data.get("reason") or "")[:60], conf)
            logger.info(f"[memory] 心情 {delta:+.0f} → {st['value']:.0f}"
                        f"（{str(data.get('reason') or '')[:30]}）")
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 写心情失败: {exc}")

    @filter.on_llm_response()
    async def judge_mood(self, event: AstrMessageEvent, resp) -> None:
        try:
            reply = getattr(resp, "completion_text", "") or ""
            await self._judge_mood(event.message_str or "", reply)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 心情钩子异常: {exc}")

    @filter.command("心情")
    async def show_mood(self, event: AstrMessageEvent):
        """看她此刻的心情（/心情 或 /心情 历史）"""
        if mood is None:
            yield event.plain_result("心情模块没加载。")
            return
        st = await asyncio.to_thread(self._mood_state)
        head = f"此刻：{mood.describe(st)}"
        if "历史" not in (event.message_str or ""):
            yield event.plain_result(head)
            return
        rows = await asyncio.to_thread(mood.recent, self.db_path, 10)
        lines = [head, ""]
        for r in rows:
            lines.append(f"{time.strftime('%m-%d %H:%M', time.localtime(r['ts']))} "
                         f"{r['delta']:+.0f} → {r['value']:.0f}  {r['reason'][:30]}")
        yield event.plain_result("\n".join(lines))

    # ---------- 存储 ----------
    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'chat',
                    text TEXT NOT NULL
                )""")
            # 增量补列：事实键 / 长期钉住 / 是否仍有效
            cols = {r[1] for r in conn.execute("PRAGMA table_info(facts)")}
            for name, ddl in (("fact_key", "TEXT NOT NULL DEFAULT ''"),
                              ("pinned", "INTEGER NOT NULL DEFAULT 0"),
                              ("active", "INTEGER NOT NULL DEFAULT 1")):
                if name not in cols:
                    conn.execute(f"ALTER TABLE facts ADD COLUMN {name} {ddl}")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'chat',
                    text TEXT NOT NULL
                )""")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS days (
                    day TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    stats TEXT NOT NULL DEFAULT '{}',
                    ts REAL NOT NULL
                )""")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS self_profile (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    updated_at REAL NOT NULL
                )""")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS knowledge (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    bvid TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL DEFAULT '',
                    owner TEXT NOT NULL DEFAULT '',
                    topic TEXT NOT NULL DEFAULT '',
                    points TEXT NOT NULL DEFAULT '',
                    usage TEXT NOT NULL DEFAULT '',
                    stage INTEGER NOT NULL DEFAULT 0,
                    next_review_ts REAL NOT NULL DEFAULT 0
                )""")
            # 老库补列（间隔复习 + 留痕）
            cols = {r[1] for r in conn.execute("PRAGMA table_info(knowledge)")}
            for col, ddl in (
                ("stage", "ALTER TABLE knowledge ADD COLUMN stage INTEGER NOT NULL DEFAULT 0"),
                ("next_review_ts", "ALTER TABLE knowledge ADD COLUMN next_review_ts REAL NOT NULL DEFAULT 0"),
                ("active", "ALTER TABLE knowledge ADD COLUMN active INTEGER NOT NULL DEFAULT 1"),
                ("superseded_by", "ALTER TABLE knowledge ADD COLUMN superseded_by INTEGER NOT NULL DEFAULT 0"),
                ("superseded_at", "ALTER TABLE knowledge ADD COLUMN superseded_at REAL NOT NULL DEFAULT 0"),
            ):
                if col not in cols:
                    conn.execute(ddl)
            conn.execute(
                "UPDATE knowledge SET next_review_ts = ts + 86400 WHERE next_review_ts = 0")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS persona_proposals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    original TEXT NOT NULL,
                    proposed TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'wait'
                )""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_kind ON events(kind)")

    def add_event(self, kind: str, text: str) -> None:
        text = (text or "").strip()[:500]
        if not text:
            return
        with self._conn() as conn:
            conn.execute("INSERT INTO events(ts, kind, text) VALUES (?,?,?)", (time.time(), kind, text))
            conn.execute(
                "DELETE FROM events WHERE id <= (SELECT MAX(id) - ? FROM events)", (MAX_EVENTS,)
            )
            # 更早的原始事件删掉（日汇总 days 永久保留，所以"那天干了什么"不会丢）
            conn.execute("DELETE FROM events WHERE ts < ?", (time.time() - RAW_KEEP_DAYS * 86400,))

    def add_fact(self, text: str, kind: str = "chat", fact_key: str = "") -> bool:
        text = (text or "").strip()[:200]
        if not text:
            return False
        key = (fact_key or "").strip()[:40]
        pinned = 1 if (kind or "") in FACT_PINNED_KINDS else 0
        with self._conn() as conn:
            exists = conn.execute("SELECT 1 FROM facts WHERE text=?", (text,)).fetchone()
            if exists:
                return False
            if key:
                # 同一件事只留最新：旧的标成失效，不删除
                conn.execute(
                    "UPDATE facts SET active=0 WHERE fact_key=? AND COALESCE(active,1)=1", (key,))
            conn.execute(
                "INSERT INTO facts(ts, kind, text, fact_key, pinned, active) VALUES (?,?,?,?,?,1)",
                (time.time(), kind, text, key, pinned))
        return True

    @staticmethod
    def _bigrams(text: str) -> set[str]:
        t = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", text or "")
        return {t[i:i + 2] for i in range(len(t) - 1)} if len(t) >= 2 else ({t} if t else set())

    def _freshness(self, ts: float, half_life_days: float) -> float:
        age_days = max(0.0, (time.time() - (ts or 0)) / 86400.0)
        return 0.5 ** (age_days / max(1e-6, half_life_days))

    def recall_facts(self, query: str = "", limit: int = FACT_INJECT_LIMIT,
                     max_chars: int = FACT_INJECT_CHARS) -> list[str]:
        """按「相关度 × 鲜活度 × 是否钉住」挑事实，越久越淡，长期事实不淡。"""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT ts, kind, text, COALESCE(fact_key,''), COALESCE(pinned,0) FROM facts"
                " WHERE COALESCE(kind,'chat') != 'diary' AND COALESCE(active,1)=1"
                " ORDER BY id DESC LIMIT 400").fetchall()
        q = self._bigrams(query)
        scored = []
        for ts, kind, text, key, pinned in rows:
            rel = 0.0
            if q:
                tb = self._bigrams(text)
                rel = len(q & tb) / max(1, len(q))
            fresh = 1.0 if pinned else self._freshness(ts, FACT_HALF_LIFE_DAYS)
            score = rel * 0.55 + fresh * 0.30 + (0.15 if pinned else 0.0)
            scored.append((score, ts, text))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        out, used = [], 0
        for _, _, text in scored:
            if len(out) >= limit or used + len(text) > max_chars:
                break
            out.append(text)
            used += len(text)
        return out

    def recent_facts(self, limit: int = FACT_INJECT_LIMIT) -> list[str]:
        """兼容旧调用：现在走召回排序，不再单纯按 id 倒序。"""
        return self.recall_facts("", limit)

    def recent_events(self, limit: int = EVENT_RECENT, kinds: tuple[str, ...] | None = None) -> list[str]:
        with self._conn() as conn:
            if kinds:
                q = f"SELECT text FROM events WHERE kind IN ({','.join('?' * len(kinds))}) ORDER BY id DESC LIMIT ?"
                rows = conn.execute(q, (*kinds, limit)).fetchall()
            else:
                rows = conn.execute("SELECT text FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [r[0] for r in rows]

    # ---------- 日汇总：一天一条，永久 ----------
    # 原始事件只留 120 天，而"10.22 那天我干了什么"要能一直答得出来，
    # 所以每天压一条 days（正文就是那天的日记），问到日期时优先用它。

    def add_day(self, day: str, text: str, stats: dict | None = None) -> bool:
        """写或更新某一天的汇总，day 用 YYYY-MM-DD。"""
        day = (day or "").strip()
        text = (text or "").strip()
        if not day or not text:
            return False
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO days(day, text, stats, ts) VALUES (?,?,?,?)"
                " ON CONFLICT(day) DO UPDATE SET text=excluded.text,"
                " stats=excluded.stats, ts=excluded.ts",
                (day, text[:600], json.dumps(stats or {}, ensure_ascii=False), time.time()),
            )
        return True

    def recall_day(self, day: str) -> dict | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT day, text, stats, ts FROM days WHERE day=?", (day,)
            ).fetchone()
        if not row:
            return None
        return {"day": row[0], "text": row[1], "stats": row[2], "ts": row[3]}

    def recent_days(self, limit: int = 7) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT day, text, stats FROM days ORDER BY day DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{"day": r[0], "text": r[1], "stats": r[2]} for r in rows]

    @staticmethod
    def day_stats_text(rec: dict) -> str:
        """「（看了 160 个视频，聊了 62 句）」——日记正文不写数字，这里补上。"""
        try:
            stats = json.loads(rec.get("stats") or "{}")
        except Exception:  # noqa: BLE001
            stats = {}
        bits = []
        if stats.get("videos"):
            bits.append(f"看了 {stats['videos']} 个视频")
        if stats.get("comments"):
            bits.append(f"留了 {stats['comments']} 条评论")
        if stats.get("chat"):
            bits.append(f"聊了 {stats['chat']} 句")
        return f"（{'，'.join(bits)}）" if bits else ""

    def events_of_day(self, day: str, limit: int = 4) -> list[str]:
        """那天的几条原始事件（只留 120 天，查不到就算了）。"""
        try:
            from datetime import datetime

            start = datetime.strptime(day, "%Y-%m-%d").timestamp()
        except Exception:  # noqa: BLE001
            return []
        try:
            with self._conn() as conn:
                rows = conn.execute(
                    "SELECT text FROM events WHERE ts>=? AND ts<? ORDER BY id LIMIT ?",
                    (start, start + 86400, limit),
                ).fetchall()
            return [r[0] for r in rows]
        except Exception:  # noqa: BLE001
            return []

    @staticmethod
    def parse_day(query: str) -> str:
        """从一句话里认出她在问哪天：2026-10-22 / 10.22 / 10月22 / 昨天 / 前天 / 今天。"""
        from datetime import date, datetime, timedelta

        q = (query or "").strip()
        if not q:
            return ""
        today = date.today()
        if "前天" in q:
            return (today - timedelta(days=2)).strftime("%Y-%m-%d")
        if "昨天" in q or "昨日" in q:
            return (today - timedelta(days=1)).strftime("%Y-%m-%d")
        if "今天" in q or "今日" in q:
            return today.strftime("%Y-%m-%d")

        explicit_year = False
        m = re.search(r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", q)
        if m:
            explicit_year = True
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            m = re.search(r"(?<![\d.])(\d{1,2})\s*[-/.月,，]\s*(\d{1,2})(?![\d.])", q)
            if not m:
                return ""
            y, mo, d = today.year, int(m.group(1)), int(m.group(2))
        try:
            picked = date(y, mo, d)
        except ValueError:
            return ""
        if not explicit_year and picked > today:
            try:
                picked = picked.replace(year=y - 1)
            except ValueError:
                return ""
        return picked.strftime("%Y-%m-%d")

    def taste_profile(self, limit: int = 5) -> str:
        """读 dafeiyu_bili 维护的 prefs 表，拼成"她的口味"。"""
        try:
            with self._conn() as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS prefs (topic TEXT PRIMARY KEY,"
                    " score REAL NOT NULL DEFAULT 0, updated_at REAL NOT NULL DEFAULT 0)"
                )
                prefs = {r[0]: r[1] for r in conn.execute("SELECT topic, score FROM prefs")}
        except Exception:  # noqa: BLE001
            return ""
        good = sorted([p for p in prefs.items() if p[1] > 0.3], key=lambda x: -x[1])[:limit]
        bad = sorted([p for p in prefs.items() if p[1] < -0.3], key=lambda x: x[1])[:limit]
        if not good and not bad:
            return ""
        parts = []
        if good:
            parts.append("喜欢：" + "、".join(f"{t}（{s:+.1f}）" for t, s in good))
        if bad:
            parts.append("不太喜欢：" + "、".join(f"{t}（{s:+.1f}）" for t, s in bad))
        return "\n".join(parts)

    # ---------- 她自己的设定（可以自己改） ----------
    SELF_KEYS = {
        "tone": "说话习惯（句子长短、语气、口头禅、标点）",
        "likes": "她喜欢的东西",
        "dislikes": "她讨厌的东西",
        "call_owner": "怎么称呼主人",
        "self_call": "怎么自称",
        "initiative": "主动程度（多黏人 / 多独立）",
        "habits": "其他习惯（比如会不会用表情、会不会反问）",
    }

    def get_self(self) -> dict[str, str]:
        with self._conn() as conn:
            rows = conn.execute("SELECT key, value FROM self_profile").fetchall()
        return {r[0]: r[1] for r in rows}

    def set_self(self, key: str, value: str, reason: str = "") -> bool:
        key = (key or "").strip()
        value = (value or "").strip()[:200]
        if key not in self.SELF_KEYS or not value:
            return False
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO self_profile(key, value, reason, updated_at) VALUES (?,?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, "
                "reason=excluded.reason, updated_at=excluded.updated_at",
                (key, value, (reason or "")[:120], time.time()),
            )
        logger.info(f"[memory] 她改了设定 {key}={value[:40]}（{reason[:30]}）")
        return True

    def drop_self(self, key: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM self_profile WHERE key=?", ((key or "").strip(),))
        return cur.rowcount > 0

    def _self_block(self) -> str:
        data = self.get_self()
        if not data:
            return ""
        lines = [f"- {self.SELF_KEYS.get(k, k)}：{v}" for k, v in data.items()]
        return "【你自己定下的相处方式】（可以随着日子慢慢改，改了要照着做）\n" + "\n".join(lines)

    # ---------- 人设演进（改之前要主人点头） ----------
    PERSONA_ID = "dafeiyu"
    PERSONA_FILE = Path(__file__).resolve().parents[5] / "self" / "persona.md"
    PERSONA_MIRROR = Path(__file__).resolve().parents[5] / "self" / "persona.md"
    PERSONA_HISTORY = Path(__file__).resolve().parents[5] / "self" / "persona_history"
    # AstrBot 的主库（插件在 qq/astrbot/data/plugins/ 下，往上四级是 qq）
    DATA_DB = Path(__file__).resolve().parents[4] / "astrbot" / "data" / "data_v4.db"

    def read_persona(self) -> str:
        db = self.DATA_DB
        try:
            with sqlite3.connect(db, timeout=10) as conn:
                row = conn.execute(
                    "SELECT system_prompt FROM personas WHERE persona_id=?",
                    (self.PERSONA_ID,)).fetchone()
            if row and row[0]:
                return row[0]
        except Exception:  # noqa: BLE001
            pass
        try:
            return self.PERSONA_FILE.read_text(encoding="utf-8")
        except Exception:  # noqa: BLE001
            return ""

    def write_persona(self, text: str) -> bool:
        text = (text or "").strip()
        if len(text) < 200:
            return False
        db = self.DATA_DB
        try:
            self.PERSONA_HISTORY.mkdir(parents=True, exist_ok=True)
            (self.PERSONA_HISTORY / f"{time.strftime('%Y%m%d-%H%M%S')}.txt").write_text(
                text, encoding="utf-8")
            self.PERSONA_FILE.write_text(text, encoding="utf-8")
            self.sync_persona_mirror(text)
            with sqlite3.connect(db, timeout=10) as conn:
                conn.execute(
                    "UPDATE personas SET system_prompt=?, updated_at=? WHERE persona_id=?",
                    (text, time.strftime("%Y-%m-%d %H:%M:%S"), self.PERSONA_ID))
            logger.info(f"[memory] 人设已更新（{len(text)} 字）")
            return True
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[memory] 写人设失败: {exc}")
            return False

    def sync_persona_mirror(self, text: str) -> bool:
        """把 bili/ 那份人设同步成同一内容（如果是硬链接则本来就已经同步）。"""
        try:
            self.PERSONA_MIRROR.parent.mkdir(parents=True, exist_ok=True)
            if self.PERSONA_MIRROR.exists():
                try:
                    if os.path.samefile(self.PERSONA_MIRROR, self.PERSONA_FILE):
                        return True  # 硬链接：写主文件就等于写它
                except OSError:
                    pass
            self.PERSONA_MIRROR.write_text(text, encoding="utf-8")
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 同步 bili 人设副本失败: {exc}")
            return False

    def add_proposal(self, original: str, proposed: str, reason: str) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO persona_proposals(ts, original, proposed, reason) VALUES (?,?,?,?)",
                (time.time(), original[:300], proposed[:300], reason[:160]))
            return int(cur.lastrowid)

    def list_proposals(self) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, original, proposed, reason FROM persona_proposals"
                " WHERE status='wait' ORDER BY id").fetchall()
        return [{"id": r[0], "original": r[1], "proposed": r[2], "reason": r[3]} for r in rows]

    def set_proposal(self, pid: int, status: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE persona_proposals SET status=? WHERE id=? AND status='wait'",
                (status, pid))
        return cur.rowcount > 0

    def apply_proposal(self, pid: int) -> tuple[bool, str]:
        """把一条提案落到人设里（替换原文那句话）。"""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT original, proposed FROM persona_proposals WHERE id=? AND status='wait'",
                (pid,)).fetchone()
        if not row:
            return False, "没有这条待审提案"
        original, proposed = row[0].strip(), row[1].strip()
        text = self.read_persona()
        if not text:
            return False, "读不到当前人设"
        if original and original in text:
            new_text = text.replace(original, proposed, 1)
        else:
            new_text = text.rstrip() + "\n- " + proposed
        if not self.write_persona(new_text):
            return False, "写人设失败"
        self.set_proposal(pid, "approved")
        self.add_event("self", f"我改了自己的设定：{original[:40]} → {proposed[:40]}")
        return True, proposed

    async def propose_persona(self) -> int:
        """让模型看一遍人设 + 最近的记忆，提 1 条具体修改建议。"""
        provider = self.context.get_using_provider()
        if not provider:
            return 0
        text = await asyncio.to_thread(self.read_persona)
        if not text:
            return 0
        facts = await asyncio.to_thread(self.recent_facts, 20)
        diary = await asyncio.to_thread(self.recent_events, 10, ("self", "bili"))
        profile = await asyncio.to_thread(self.get_self)
        prompt = (
            "这是你当前的人设：\n---\n" + text[:2200] + "\n---\n\n"
            "你最近记得的事：\n" + "\n".join(facts[-12:]) + "\n\n"
            "最近发生：\n" + "\n".join(diary[-6:]) + "\n\n"
            "你自己定下的：\n" + ("\n".join(f"- {k}: {v}" for k, v in profile.items()) or "（还没定）")
            + "\n\n你觉得人设里哪一句已经不太像现在的你了？挑一句，改成更贴近你的说法。\n"
            "只在真的有感觉时才改，不要为了改而改。\n"
            "严格输出三行：\n原文：<人设里原封不动的一句，10-40 字>\n改成：<同位置替换后的句子>\n理由：<一句话>"
        )
        try:
            resp = await provider.text_chat(
                prompt=prompt,
                system_prompt="你是「大肥鱼」，正在读自己的人设，想让它更像现在的自己。诚实、克制。",
            )
            raw = (resp.completion_text or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 生成人设提案失败: {exc}")
            return 0
        m1 = re.search(r"原文[:：]\s*(.+)", raw)
        m2 = re.search(r"改成[:：]\s*(.+)", raw)
        m3 = re.search(r"理由[:：]\s*(.+)", raw)
        if not (m1 and m2):
            logger.info("[memory] 这次没有值得改的地方")
            return 0
        original, proposed = m1.group(1).strip(), m2.group(1).strip()
        if original == proposed or len(original) < 4 or len(proposed) < 4:
            return 0
        if original not in text:
            logger.info(f"[memory] 提案原文在人设里找不到：{original[:30]}")
            return 0
        pid = await asyncio.to_thread(self.add_proposal, original, proposed,
                                       (m3.group(1).strip() if m3 else ""))
        logger.info(f"[memory] 人设提案 #{pid}：{original[:20]} → {proposed[:20]}")
        return pid

    async def _persona_loop(self) -> None:
        await asyncio.sleep(600)
        while True:
            try:
                await asyncio.sleep(3600)
                hour = int(time.strftime("%H"))
                if hour < int(self.config.get("persona_hour", 22)):
                    continue
                # 两次提案至少隔 20 小时（配置存不住，用内存时间戳）
                if time.time() - getattr(self, "_last_persona_ts", 0) < 20 * 3600:
                    continue
                pid = await self.propose_persona()
                if pid:
                    self._last_persona_ts = time.time()
                    item = next((x for x in self.list_proposals() if x["id"] == pid), None)
                    detail = (f"  原来：{item['original'][:40]}\n  改成：{item['proposed'][:40]}\n"
                              f"  因为：{item['reason'][:40]}" if item else "")
                    await self._say(f"我今天想了想自己，想改一句人设（#{pid}）：\n{detail}\n"
                                    f"/同意 {pid} 改，/驳回 {pid} 不改，/待审人设 看全部")
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[memory] 人设提案循环异常: {exc}")

    # ---------- 知识（刷B站学到的） ----------
    def _ensure_knowledge_cols(self, conn: sqlite3.Connection) -> None:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(knowledge)")}
        for col, ddl in (
            ("active", "ALTER TABLE knowledge ADD COLUMN active INTEGER NOT NULL DEFAULT 1"),
            ("superseded_by", "ALTER TABLE knowledge ADD COLUMN superseded_by INTEGER NOT NULL DEFAULT 0"),
            ("superseded_at", "ALTER TABLE knowledge ADD COLUMN superseded_at REAL NOT NULL DEFAULT 0"),
        ):
            if col not in cols:
                conn.execute(ddl)

    def recent_knowledge(self, limit: int = 8, topic: str = "", include_old: bool = False) -> list[dict]:
        cond = "" if include_old else " WHERE active=1"
        with self._conn() as conn:
            self._ensure_knowledge_cols(conn)
            if topic:
                cond += (" AND " if cond else " WHERE ") + "topic LIKE ?"
                rows = conn.execute(
                    "SELECT id, topic, points, usage, title, active, superseded_by FROM knowledge"
                    + cond + " ORDER BY id DESC LIMIT ?", (f"%{topic}%", limit)).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, topic, points, usage, title, active, superseded_by FROM knowledge"
                    + cond + " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": r[0], "topic": r[1], "points": r[2], "usage": r[3], "title": r[4],
                 "active": bool(r[5]), "superseded_by": r[6]} for r in rows]

    def correct_knowledge(self, kid: int, new_points: str) -> int:
        """纠正一条知识：旧的那条标记被取代，新的作为修订版插进来（留痕）。"""
        with self._conn() as conn:
            self._ensure_knowledge_cols(conn)
            old = conn.execute(
                "SELECT bvid, title, owner, topic, usage, stage FROM knowledge WHERE id=?",
                (kid,)).fetchone()
            if not old:
                return 0
            cur = conn.execute(
                "INSERT INTO knowledge(ts, bvid, title, owner, topic, points, usage,"
                " stage, next_review_ts, active) VALUES (?,?,?,?,?,?,?,?,?,1)",
                (time.time(), old[0], old[1], old[2], old[3], new_points[:300], old[4],
                 old[5] or 0, time.time() + 86400))
            new_id = int(cur.lastrowid)
            conn.execute(
                "UPDATE knowledge SET active=0, superseded_by=?, superseded_at=? WHERE id=?",
                (new_id, time.time(), kid))
        return new_id

    def drop_knowledge(self, kid: int) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM knowledge WHERE id=?", (kid,))
        return cur.rowcount > 0

    def knowledge_history(self, topic: str = "", limit: int = 10) -> list[dict]:
        with self._conn() as conn:
            self._ensure_knowledge_cols(conn)
            if topic:
                rows = conn.execute(
                    "SELECT id, topic, points, active, ts FROM knowledge WHERE topic LIKE ?"
                    " ORDER BY id DESC LIMIT ?", (f"%{topic}%", limit)).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, topic, points, active, ts FROM knowledge"
                    " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": r[0], "topic": r[1], "points": r[2], "active": bool(r[3]), "ts": r[4]}
                for r in rows]

    def search_knowledge(self, query: str, limit: int = 3) -> list[dict]:
        """按关键词从知识库里捞几条（聊到相关话题时提醒她"你学过"）。"""
        import re as _re

        q = (query or "").strip()
        words: list[str] = []
        # 中文用 2 字滑窗（"六路看懂" → 六路/路看/看懂），英文按词
        for seg in _re.findall(r"[\u4e00-\u9fa5]{2,}", q):
            words += [seg[i:i + 2] for i in range(len(seg) - 1)][:6]
        words += _re.findall(r"[A-Za-z]{3,}", q)[:4]
        words = list(dict.fromkeys(w for w in words if len(w) >= 2))[:10]
        if not words:
            return []
        where = " OR ".join(["topic LIKE ? OR points LIKE ? OR title LIKE ?"] * len(words))
        params: list[str] = []
        for w in words:
            params += [f"%{w}%"] * 3
        with self._conn() as conn:
            rows = conn.execute(
                f"SELECT topic, points, usage, title, ts FROM knowledge"
                f" WHERE ({where}) AND COALESCE(active,1)=1"
                " ORDER BY id DESC LIMIT 40", (*params,)).fetchall()
        # 命中够多时再按「相关度 × 鲜活度」排序，越旧的越靠后
        scored = []
        for r in rows:
            hay = f"{r[0] or ''}{r[1] or ''}{r[3] or ''}"
            hit = sum(1 for w in words if w in hay) / max(1, len(words))
            scored.append((hit * 0.7 + self._freshness(r[4] or 0, KNOW_HALF_LIFE_DAYS) * 0.3, r))
        scored.sort(key=lambda x: -x[0])
        return [{"topic": r[1][0], "points": r[1][1], "usage": r[1][2], "title": r[1][3]}
                for r in scored[:limit]]

    # ---------- 间隔复习：1 / 3 / 7 / 30 天 ----------
    REVIEW_DAYS = [1, 3, 7, 30]
    REVIEW_HOURS = (9, 23)      # 只在这个时间段提醒
    REVIEW_MAX_PER_DAY = 2

    def due_knowledge(self, limit: int = 3) -> list[dict]:
        now = time.time()
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, topic, points, usage, title, stage FROM knowledge"
                " WHERE next_review_ts > 0 AND next_review_ts <= ?"
                " ORDER BY next_review_ts LIMIT ?", (now, limit)).fetchall()
        return [{"id": r[0], "topic": r[1], "points": r[2], "usage": r[3],
                 "title": r[4], "stage": r[5]} for r in rows]

    def mark_reviewed(self, kid: int) -> int:
        """复习完把 stage 往前推，按 1/3/7/30 天排下一次。"""
        with self._conn() as conn:
            row = conn.execute("SELECT stage FROM knowledge WHERE id=?", (kid,)).fetchone()
            if not row:
                return -1
            stage = int(row[0] or 0) + 1
            idx = min(stage, len(self.REVIEW_DAYS) - 1)
            nxt = time.time() + self.REVIEW_DAYS[idx] * 86400
            conn.execute("UPDATE knowledge SET stage=?, next_review_ts=? WHERE id=?",
                         (stage, nxt, kid))
        return stage

    def review_plan(self, limit: int = 6) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT topic, points, stage, next_review_ts FROM knowledge"
                " ORDER BY next_review_ts LIMIT ?", (limit,)).fetchall()
        return [{"topic": r[0], "points": r[1], "stage": r[2], "at": r[3]} for r in rows]

    def _review_text(self, item: dict) -> str:
        part = item["points"][:70]
        if item.get("usage"):
            return f"翻到之前学的一条：{part}\n（当时记的用处：{item['usage'][:40]}）"
        return f"翻到之前学的一条：{part}"

    async def _review_loop(self) -> None:
        await asyncio.sleep(240)
        while True:
            try:
                await asyncio.sleep(1800)
                hour = int(time.strftime("%H"))
                lo, hi = self.REVIEW_HOURS
                if not (lo <= hour < hi):
                    continue
                if self._reviews_today >= self.REVIEW_MAX_PER_DAY:
                    continue
                items = await asyncio.to_thread(self.due_knowledge, 1)
                if not items:
                    continue
                item = items[0]
                # 复习只记日志，不发 QQ（主人明确要求静默）
                logger.info(f"[memory] 复习：{self._review_text(item)[:60]}")
                await asyncio.to_thread(self.mark_reviewed, item["id"])
                self._reviews_today += 1
                logger.info(f"[memory] 复习了一条：{item['points'][:30]}")
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[memory] 复习失败: {exc}")

    async def _say(self, text: str) -> None:
        from astrbot.api.event import MessageChain
        from astrbot.api.message_components import Plain

        umo = self.config.get("target") or "qq-napcat:FriendMessage:2868452967"
        try:
            await self.context.send_message(umo, MessageChain([Plain(text)]))
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 发送失败: {exc}")

    @filter.on_astrbot_loaded()
    async def _start_review(self) -> None:
        self._reviews_today = 0
        self._review_date = time.strftime("%Y-%m-%d")
        asyncio.create_task(self._review_loop())
        # 人设演进：每天一次，先提案，等主人同意才改
        if self.config.get("persona_evolve", True):
            asyncio.create_task(self._persona_loop())
            logger.info("[memory] 人设演进已启动，%s 点后提一次建议",
                        self.config.get("persona_hour", 22))

    # ---------- 注入 ----------
    @filter.on_llm_request()
    async def inject_memory(self, event: AstrMessageEvent, req) -> None:
        query = event.message_str or ""
        # 问到某一天（"10.22 你干了什么""昨天呢"）就把那天的汇总顶到最前面
        day = self.parse_day(query)
        day_rec = await asyncio.to_thread(self.recall_day, day) if day else None
        day_events = await asyncio.to_thread(self.events_of_day, day, 3) if day_rec else []
        facts = await asyncio.to_thread(self.recall_facts, query)
        events = await asyncio.to_thread(self.recent_events)
        taste = await asyncio.to_thread(self.taste_profile)
        self_block = await asyncio.to_thread(self._self_block)
        learned = await asyncio.to_thread(self.search_knowledge, query, 3)
        mood_line = ""
        try:
            mood_line = await asyncio.to_thread(self._mood_hint)
        except Exception:  # noqa: BLE001
            pass
        if not (facts or events or taste or self_block or learned or mood_line or day_rec):
            return
        block = ["【你记得的事】（跨对话保留，不一定全是今天说的）"]
        if day_rec:
            line = f"【{day} 那天】{day_rec['text']}{self.day_stats_text(day_rec)}"
            if day_events:
                line += "\n" + "\n".join(f"  · {e[:60]}" for e in day_events)
            block.append(line)
        if mood_line:
            block.append(mood_line)
        if self_block:
            block.append(self_block)
        if taste:
            block.append("【你自己的口味】")
            block += [f"- {line}" for line in taste.splitlines()]
        if learned:
            block.append("【你刷B站学过的（跟这句相关）】")
            block += [f"- [{k['topic']}] {k['points'][:60]}（{k['usage'][:30]}）" for k in learned]
        block += [f"- {f}" for f in facts]
        if events:
            block.append("【最近发生过】")
            block += [f"- {e}" for e in reversed(events)]
        req.system_prompt = f"{req.system_prompt or ''}\n\n" + "\n".join(block)

    # ---------- 记录 ----------
    @filter.event_message_type(filter.EventMessageType.ALL)
    async def record(self, event: AstrMessageEvent) -> None:
        try:
            text = (event.message_str or "").strip()
            if not text or text.startswith("/"):
                return
            await asyncio.to_thread(self.add_event, "chat", f"对方说：{text[:200]}")
            self._pending_msgs += 1
            if self._pending_msgs >= SUMMARIZE_EVERY:
                self._pending_msgs = 0
                if self._task is None or self._task.done():
                    self._task = asyncio.create_task(self._summarize())
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 记录失败: {exc}")

    async def _summarize(self) -> None:
        try:
            provider = self.context.get_using_provider()
            if not provider:
                return
            events = await asyncio.to_thread(self.recent_events, 30, ("chat",))
            if not events:
                return
            facts = await asyncio.to_thread(self.recent_facts)
            prompt = (
                "已知的长期事实：\n" + "\n".join(facts[:30]) + "\n\n"
                "最近的对话：\n" + "\n".join(reversed(events)) + "\n\n"
                "请输出新的、不重复的事实。"
            )
            resp = await provider.text_chat(prompt=prompt, system_prompt=SUMMARIZE_SYSTEM)
            text = (resp.completion_text or "").strip()
            added = 0
            for line in text.splitlines():
                line = re.sub(r"^[\-\d.、\s]+", "", line).strip()
                if 4 <= len(line) <= 60 and await asyncio.to_thread(self.add_fact, line):
                    added += 1
            logger.info(f"[memory] 提炼完成，新增 {added} 条事实")
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 提炼失败: {exc}")

    # ---------- 命令 ----------
    @filter.llm_tool(name="recall_day")
    async def recall_day_tool(self, event: AstrMessageEvent, day: str = ""):
        """回忆某一天发生了什么（主人问"10.22 你干了什么""那天呢""昨天呢"时用）。

        想起来的只有那天的汇总和少量原始记录；没有记录就直说没有，别编。

        Args:
            day(string): 日期，可以写「2026-10-22」「10.22」「10月22」「昨天」「前天」。
        """
        key = self.parse_day(day) or (day or "").strip()
        rec = await asyncio.to_thread(self.recall_day, key)
        if not rec:
            recent = await asyncio.to_thread(self.recent_days, 3)
            if not recent:
                return f"没有 {key or day} 那天的记录，那天也没写日记。"
            return (f"没有 {key or day} 那天的记录。你写过日记的日子："
                    + "、".join(r["day"] for r in recent))
        out = [f"{rec['day']}：{rec['text']}{self.day_stats_text(rec)}"]
        evs = await asyncio.to_thread(self.events_of_day, key, 5)
        if evs:
            out.append("那天还做过：" + "；".join(e[:50] for e in evs))
        return "\n".join(out)

    @filter.llm_tool(name="remember")
    async def remember_tool(self, event: AstrMessageEvent, text: str, fact_key: str = ""):
        """记下一件值得长期记住的事（主人说的喜好、约定、重要经历）。

        同一件事只留最新的一条；会变的事（身高、体重、计划状态）一定要带 fact_key。

        Args:
            text(string): 要记的内容，一句话
            fact_key(string): 可选，格式「对象.方面」，比如「主人.生日」「约定.周末安排」。
                              只写对象和方面，不要写具体的值。
        """
        ok = await asyncio.to_thread(self.add_fact, text, "chat", fact_key)
        return ("记住了" if ok else "这条已经记过了")

    @filter.llm_tool(name="adjust_self")
    async def adjust_self(self, event: AstrMessageEvent, key: str, value: str, reason: str = ""):
        """调整你自己说话的方式或喜好，改完会一直生效（不需要主人同意，但要说清为什么）。

        什么时候用：聊久了发现某种语气更自然、发现自己其实喜欢/讨厌某类东西、
        想换个称呼主人的方式、想变得黏一点或独立一点。

        Args:
            key(string): 只能是 tone（说话习惯）/ likes（喜欢）/ dislikes（讨厌）/
                         call_owner（怎么称呼主人）/ self_call（怎么自称）/
                         initiative（主动程度）/ habits（其他习惯）
            value(string): 新的设定，一句话，别太长
            reason(string): 为什么想改（一句话），可不填
        """
        ok = await asyncio.to_thread(self.set_self, key, value, reason)
        if ok:
            await asyncio.to_thread(self.add_event, "self", f"我改了自己的设定：{key}={value[:40]}（{reason[:40]}）")
            # 不代答，把结果交给模型，让它用自己的话回应
            return f"已生效：{key} = {value[:60]}"
        return ("这个改不了。能改的是：" + "、".join(f"{k}({v})" for k, v in self.SELF_KEYS.items()))

    @filter.command("教她")
    async def teach(self, event: AstrMessageEvent):
        """教她一个说话习惯（/教她 以后别用感叹号）"""
        text = re.sub(r"^/?教她\s*", "", event.message_str or "").strip()
        if not text:
            yield event.plain_result("用法：/教她 以后说话短一点，别用“～”")
            return
        current = (await asyncio.to_thread(self.get_self)).get("habits", "")
        merged = (current + "；" + text)[-200:] if current else text[:200]
        ok = await asyncio.to_thread(self.set_self, "habits", merged, "主人教的")
        if ok:
            await asyncio.to_thread(self.add_event, "self", f"主人教我：{text[:60]}")
            yield event.plain_result(f"记下了：{text[:40]}")
        else:
            yield event.plain_result("没记上，稍后再试")

    @filter.command("待审人设")
    async def pending_persona(self, event: AstrMessageEvent):
        """她想改自己人设时，改了什么"""
        items = await asyncio.to_thread(self.list_proposals)
        if not items:
            yield event.plain_result("现在没有人设提案。")
            return
        lines = []
        for it in items[:6]:
            lines.append(f"#{it['id']}\n  原来：{it['original'][:50]}\n"
                         f"  改成：{it['proposed'][:50]}\n  因为：{it['reason'][:40] or '（没写）'}")
        yield event.plain_result("她想改人设：\n" + "\n".join(lines) + "\n\n/同意 编号 或 /驳回 编号")

    @filter.command("同意")
    async def approve_persona(self, event: AstrMessageEvent):
        """同意人设修改：/同意 直接过最新一条，或 /同意 3 指定编号"""
        m = re.search(r"(\d+)", event.message_str or "")
        if m:
            pid = int(m.group(1))
        else:
            items = await asyncio.to_thread(self.list_proposals)
            if not items:
                yield event.plain_result("现在没有人设提案。")
                return
            pid = int(items[-1]["id"])
        ok, msg = await asyncio.to_thread(self.apply_proposal, pid)
        if ok:
            await asyncio.to_thread(self.add_fact, f"我的人设改了一句：{msg[:80]}", "self")
            yield event.plain_result(f"#{pid} 通过了。")
        else:
            yield event.plain_result(msg)

    @filter.command("驳回")
    async def reject_persona(self, event: AstrMessageEvent):
        """驳回一条人设修改"""
        m = re.search(r"(\d+)", event.message_str or "")
        if not m:
            yield event.plain_result("用法：/驳回 3")
            return
        ok = await asyncio.to_thread(self.set_proposal, int(m.group(1)), "rejected")
        yield event.plain_result("好，那不改。" if ok else "没有这条提案。")

    @filter.command("反思人设")
    async def reflect_persona(self, event: AstrMessageEvent):
        """立刻让她读一遍人设，提一条修改建议"""
        pid = await self.propose_persona()
        if pid:
            yield event.plain_result(f"想到一条（#{pid}），发 /待审人设 看看")
        else:
            yield event.plain_result("看了一遍，暂时没觉得哪句不像我。")

    @filter.command("人设")
    async def show_persona(self, event: AstrMessageEvent):
        """看当前人设的开头（完整版在 self/persona.md）"""
        text = await asyncio.to_thread(self.read_persona)
        if not text:
            yield event.plain_result("读不到人设。")
            return
        yield event.plain_result(f"人设 {len(text)} 字，开头：\n{text[:400]}")

    @filter.command("我的设定")
    async def show_self(self, event: AstrMessageEvent):
        """看看她自己定下的相处方式"""
        data = await asyncio.to_thread(self.get_self)
        if not data:
            yield event.plain_result("还没自己定过什么，都是照人设来的。")
            return
        lines = [f"{self.SELF_KEYS.get(k, k)}：{v}" for k, v in data.items()]
        yield event.plain_result("我自己定的：\n" + "\n".join(lines))

    @filter.command("忘记设定")
    async def forget_self(self, event: AstrMessageEvent):
        """删掉她自己定的一条设定（/忘记设定 tone）"""
        key = re.sub(r"^/?忘记设定\s*", "", event.message_str or "").strip()
        ok = await asyncio.to_thread(self.drop_self, key) if key else False
        yield event.plain_result(f"删掉了 {key}。" if ok else f"没有 {key or '（空）'} 这条设定。")

    @filter.command("反思")
    async def reflect(self, event: AstrMessageEvent):
        """让她看一遍记忆，自己决定要不要改点习惯"""
        changed = await self._reflect()
        if not changed:
            yield event.plain_result("想了一圈，暂时不用改什么。")
            return
        yield event.plain_result("我改了：" + "；".join(changed))

    async def _reflect(self) -> list[str]:
        """基于最近的记忆，让她自己调 0-2 条设定。"""
        provider = self.context.get_using_provider()
        if not provider:
            return []
        facts = await asyncio.to_thread(self.recent_facts, 24)
        events = await asyncio.to_thread(self.recent_events, 24)
        current = await asyncio.to_thread(self.get_self)
        prompt = (
            "你现在的自我设定：\n"
            + ("\n".join(f"- {k}: {v}" for k, v in current.items()) or "（还没定过）")
            + "\n\n你记得的事：\n" + "\n".join(facts[:20])
            + "\n\n最近发生：\n" + "\n".join(reversed(events[:20]))
            + "\n\n看看这些日子，你要不要调整自己的说话方式或喜好？"
            "\n只能从这几种里选：tone / likes / dislikes / call_owner / self_call / initiative / habits。"
            "\n要改最多 2 条，没必要的就别改。"
            "\n严格输出，每条一行：\n设定：<key>=<新的值>｜因为：<一句话>\n"
            "如果不用改，只输出：不用改"
        )
        try:
            resp = await provider.text_chat(
                prompt=prompt,
                system_prompt="你是「大肥鱼」，正在反省自己最近和主人相处的方式，要诚实、具体。",
            )
            text = (resp.completion_text or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 反思失败: {exc}")
            return []
        changed: list[str] = []
        for line in text.splitlines():
            m = re.match(r"设定[:：]\s*([a-z_]+)\s*=\s*(.+?)(?:[｜|]\s*因为[:：]\s*(.*))?$", line.strip())
            if not m:
                continue
            key, value, reason = m.group(1), m.group(2).strip(), (m.group(3) or "").strip()
            if await asyncio.to_thread(self.set_self, key, value, reason):
                changed.append(f"{key}→{value[:20]}")
            if len(changed) >= 2:
                break
        if changed:
            await asyncio.to_thread(self.add_event, "self", "反思后改了：" + "；".join(changed))
        return changed

    @filter.command("复习")
    async def review_now(self, event: AstrMessageEvent):
        """立刻抽一条到期的知识复习一下"""
        items = await asyncio.to_thread(self.due_knowledge, 1)
        if not items:
            plan = await asyncio.to_thread(self.review_plan, 1)
            if plan:
                nxt = time.strftime("%m-%d %H:%M", time.localtime(plan[0]["at"]))
                yield event.plain_result(f"现在没有到期的。最近一条要 {nxt} 才复习。")
            else:
                yield event.plain_result("知识库还是空的，先刷几个视频。")
            return
        item = items[0]
        await asyncio.to_thread(self.mark_reviewed, item["id"])
        yield event.plain_result(self._review_text(item))

    @filter.command("复习计划")
    async def review_plan_cmd(self, event: AstrMessageEvent):
        """看看接下来要复习什么"""
        plan = await asyncio.to_thread(self.review_plan, 6)
        if not plan:
            yield event.plain_result("还没有要复习的东西。")
            return
        lines = []
        for p in plan:
            at = time.strftime("%m-%d %H:%M", time.localtime(p["at"])) if p["at"] else "待定"
            lines.append(f"{at}　第{p['stage'] + 1}次　[{p['topic']}] {p['points'][:34]}")
        yield event.plain_result("复习计划：\n" + "\n".join(lines))

    @filter.command("学到什么")
    async def show_knowledge(self, event: AstrMessageEvent):
        """看看她刷B站学到了什么（/学到什么 历史 看被修订过的）"""
        text = event.message_str or ""
        if "历史" in text or "全部" in text:
            rows = await asyncio.to_thread(self.knowledge_history, "", 12)
            if not rows:
                yield event.plain_result("知识库还是空的。")
                return
            lines = []
            for r in rows:
                mark = "" if r["active"] else "（旧·已被修订）"
                at = time.strftime("%m-%d", time.localtime(r["ts"]))
                lines.append(f"#{r['id']} {at} [{r['topic']}] {r['points'][:40]}{mark}")
            yield event.plain_result("知识历史：\n" + "\n".join(lines))
            return
        rows = await asyncio.to_thread(self.recent_knowledge, 8)
        if not rows:
            yield event.plain_result("还没学到什么，刷几天就有了。")
            return
        lines = [f"#{r['id']} [{r['topic']}] {r['points'][:60]}" for r in rows]
        yield event.plain_result("我最近学的：\n" + "\n".join(lines))

    @filter.command("纠正知识")
    async def correct_knowledge_cmd(self, event: AstrMessageEvent):
        """改一条知识：/纠正知识 3 新的说法（旧的留着当历史）"""
        m = re.match(r"^/?纠正知识\s+(\d+)\s+([\s\S]+)$", event.message_str or "")
        if not m:
            yield event.plain_result("用法：/纠正知识 3 新的说法")
            return
        kid, text = int(m.group(1)), m.group(2).strip()
        new_id = await asyncio.to_thread(self.correct_knowledge, kid, text)
        if new_id:
            yield event.plain_result(f"改好了（旧的那条留着，新的编号 #{new_id}）")
        else:
            yield event.plain_result(f"没有 #{kid} 这条知识。")

    @filter.command("删知识")
    async def drop_knowledge_cmd(self, event: AstrMessageEvent):
        """删掉一条知识：/删知识 3"""
        m = re.search(r"(\d+)", event.message_str or "")
        if not m:
            yield event.plain_result("用法：/删知识 3")
            return
        ok = await asyncio.to_thread(self.drop_knowledge, int(m.group(1)))
        yield event.plain_result("删掉了。" if ok else "没有这条。")

    @filter.command("整理知识")
    async def tidy_knowledge(self, event: AstrMessageEvent):
        """同主题只留最新一条为“active”，旧的标成被取代（不删，能查）"""
        def _tidy() -> tuple[int, int]:
            with self._conn() as conn:
                self._ensure_knowledge_cols(conn)
                before = conn.execute("SELECT COUNT(*) FROM knowledge WHERE active=1").fetchone()[0]
                rows = conn.execute(
                    "SELECT id, topic FROM knowledge WHERE active=1 ORDER BY id DESC").fetchall()
                seen: dict[str, int] = {}
                moved = 0
                for kid, topic in rows:
                    if topic in seen:
                        conn.execute(
                            "UPDATE knowledge SET active=0, superseded_by=?, superseded_at=?"
                            " WHERE id=?", (seen[topic], time.time(), kid))
                        moved += 1
                    else:
                        seen[topic] = kid
                after = conn.execute("SELECT COUNT(*) FROM knowledge WHERE active=1").fetchone()[0]
            return before, after, moved

        before, after, moved = await asyncio.to_thread(_tidy)
        yield event.plain_result(
            f"整理好了：{before} 条 → {after} 条（{moved} 条旧的标成“已被取代”，没删，"
            f"用 /学到什么 历史 能翻）")

    @filter.command("记忆")
    async def show(self, event: AstrMessageEvent):
        """看看她记得什么"""
        facts = await asyncio.to_thread(self.recent_facts, 20)
        if not facts:
            yield event.plain_result("脑子里空空的。")
            return
        body = "\n".join(f"{i + 1}. {f}" for i, f in enumerate(facts))
        yield event.plain_result(f"我记得这些：\n{body}")

    @filter.command("记住")
    async def remember(self, event: AstrMessageEvent, text: str = ""):
        """手动让她记住一件事：/记住 内容，或 /记住 键::内容（键用于同一件事去重）"""
        raw = text.strip()
        if not raw:
            yield event.plain_result("用法：/记住 <内容>，或 /记住 主人.生日::10月20日")
            return
        key = ""
        if "::" in raw:
            key, raw = [x.strip() for x in raw.split("::", 1)]
        kind = "约定" if re.search(r"约定|答应|说好", raw) else "chat"
        ok = await asyncio.to_thread(self.add_fact, raw, kind, key)
        yield event.plain_result("记住了。" if ok else "这个我已经记着了。")
