"""大肥鱼的心情（P1）：一个会回落、会记录的心情状态。

设计参考 dsh-feiyu-mood：
- 心情值 0–100，基线 70，没事时向基线回落，半衰期约 3 小时
- 七根情绪各自向 0 衰减，半衰期约 90 分钟
- 每次变化都进时间线；「一次变化只说一次」

数据存在 self/memory/memory.db 的 mood_state / mood_emotion / mood_log 三张表里，
B站 插件也能直接调用（比如工具连续报错时让她烦躁一点）。
"""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

BASE = 70.0
MOOD_HALF_LIFE_H = 3.0
EMO_HALF_LIFE_MIN = 90.0
EMOTIONS = ("开心", "踏实", "甜蜜", "心疼", "担心", "难过", "吃醋")
MOOD_MIN, MOOD_MAX = 0.0, 100.0


@contextmanager
def _conn(db: Path):
    """一次操作一个连接，用完必关。

    `with sqlite3.connect(...) as conn` 只提交事务、不关连接；心情是每轮都要读的，
    句柄一直挂着会让 memory.db 被占住（Windows 上删不掉、备份要等 GC）。
    """
    conn = sqlite3.connect(str(db), timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def ensure(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS mood_state ("
        " id INTEGER PRIMARY KEY CHECK(id=1),"
        " value REAL NOT NULL DEFAULT 70,"
        " updated REAL NOT NULL DEFAULT 0,"
        " last_reason TEXT NOT NULL DEFAULT '',"
        " last_delta REAL NOT NULL DEFAULT 0,"
        " last_change REAL NOT NULL DEFAULT 0,"
        " last_hint REAL NOT NULL DEFAULT 0)")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS mood_emotion ("
        " name TEXT PRIMARY KEY, value REAL NOT NULL DEFAULT 0)")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS mood_log ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " ts REAL NOT NULL, delta REAL NOT NULL, value REAL NOT NULL,"
        " reason TEXT NOT NULL DEFAULT '', confidence REAL NOT NULL DEFAULT 0)")


def _decay(value: float, updated: float, now: float) -> float:
    hours = max(0.0, (now - (updated or now)) / 3600.0)
    return BASE + (value - BASE) * (0.5 ** (hours / MOOD_HALF_LIFE_H))


def get_state(db: Path) -> dict:
    with _conn(db) as conn:
        ensure(conn)
        row = conn.execute(
            "SELECT value, updated, last_reason, last_delta, last_change, last_hint"
            " FROM mood_state WHERE id=1").fetchone()
        now = time.time()
        if not row:
            conn.execute("INSERT INTO mood_state(id, value, updated) VALUES (1, ?, ?)",
                         (BASE, now))
            value, updated, reason, delta, changed, hinted = BASE, now, "", 0.0, 0.0, 0.0
        else:
            value = _decay(float(row[0]), float(row[1]), now)
            updated, reason, delta = float(row[1]), row[2] or "", float(row[3] or 0)
            changed, hinted = float(row[4] or 0), float(row[5] or 0)
            if abs(value - float(row[0])) > 0.01:
                conn.execute("UPDATE mood_state SET value=?, updated=? WHERE id=1", (value, now))
        mins = max(0.0, (now - updated) / 60.0)
        emos = {}
        for name, val in conn.execute("SELECT name, value FROM mood_emotion").fetchall():
            emos[name] = float(val) * (0.5 ** (mins / EMO_HALF_LIFE_MIN))
        return {"value": value, "emotions": emos, "updated": updated, "reason": reason,
                "delta": delta, "changed_at": changed, "hinted_at": hinted, "now": now}


def apply(db: Path, delta: float, emotions: dict | None = None,
          reason: str = "", confidence: float = 1.0) -> dict:
    """改一次心情：先衰减、再加变化、写日志。"""
    with _conn(db) as conn:
        ensure(conn)
        st = get_state(db)
        now = time.time()
        value = max(MOOD_MIN, min(MOOD_MAX, st["value"] + float(delta)))
        conn.execute(
            "INSERT INTO mood_state(id, value, updated, last_reason, last_delta, last_change)"
            " VALUES (1,?,?,?,?,?)"
            " ON CONFLICT(id) DO UPDATE SET value=excluded.value, updated=excluded.updated,"
            " last_reason=excluded.last_reason, last_delta=excluded.last_delta,"
            " last_change=excluded.last_change",
            (value, now, (reason or "")[:120], float(delta), now))
        for name in EMOTIONS:
            add = float((emotions or {}).get(name) or 0)
            cur = conn.execute("SELECT value FROM mood_emotion WHERE name=?", (name,)).fetchone()
            base = (cur[0] if cur else 0.0) * (0.5 ** (
                max(0.0, (now - st["updated"]) / 60.0) / EMO_HALF_LIFE_MIN))
            new = max(-30.0, min(30.0, base + add))
            conn.execute(
                "INSERT INTO mood_emotion(name, value) VALUES (?,?)"
                " ON CONFLICT(name) DO UPDATE SET value=excluded.value", (name, new))
        conn.execute(
            "INSERT INTO mood_log(ts, delta, value, reason, confidence) VALUES (?,?,?,?,?)",
            (now, float(delta), value, (reason or "")[:160], float(confidence)))
        conn.execute(
            "DELETE FROM mood_log WHERE id <= (SELECT MAX(id) - 400 FROM mood_log)")
    return get_state(db)


def describe(state: dict) -> str:
    v = state["value"]
    if v >= 80:
        face = "欢喜"
    elif v >= 62:
        face = "开心"
    elif v >= 42:
        face = "一般"
    elif v >= 25:
        face = "有点心疼"
    else:
        face = "难过"
    emos = sorted(state.get("emotions", {}).items(), key=lambda x: -abs(x[1]))
    top = [f"{n}{v:+.0f}" for n, v in emos[:3] if abs(v) >= 3]
    return f"{face}（{v:.0f}/100）" + (("｜" + "、".join(top)) if top else "")


def hint(db: Path, max_age_minutes: float = 40.0) -> str:
    """心情刚变过就给她一句；一次变化只说一次。"""
    st = get_state(db)
    if not st["changed_at"]:
        return ""
    if (st["now"] - st["changed_at"]) / 60.0 > max_age_minutes:
        return ""
    if st["hinted_at"] >= st["changed_at"]:
        return ""
    with _conn(db) as conn:
        conn.execute("UPDATE mood_state SET last_hint=? WHERE id=1", (st["now"],))
    why = f"（{st['reason'][:40]}）" if st["reason"] else ""
    return f"【此刻的心情】{describe(st)}{why}"


def recent(db: Path, limit: int = 8) -> list[dict]:
    with _conn(db) as conn:
        ensure(conn)
        rows = conn.execute(
            "SELECT ts, delta, value, reason FROM mood_log ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()
    return [{"ts": r[0], "delta": r[1], "value": r[2], "reason": r[3]} for r in rows]


def main(argv: list[str]) -> int:
    db = Path(__file__).resolve().parent.parent.parent / "self" / "memory" / "memory.db"
    if argv and argv[0] == "set":
        apply(db, float(argv[1]), {}, "手动设置")
        print(describe(get_state(db)))
        return 0
    print(describe(get_state(db)))
    for r in recent(db):
        print(f"  {time.strftime('%m-%d %H:%M', time.localtime(r['ts']))} "
              f"{r['delta']:+.0f} → {r['value']:.0f}  {r['reason'][:40]}")
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))
