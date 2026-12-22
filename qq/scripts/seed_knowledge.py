"""Seed a couple of knowledge rows from real videos to show the pipeline works."""
from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT.parent / "self" / "memory" / "memory.db"

ROWS = [
    ("BV1Ghpy6gE5x", "你知道吗，其实你的deepseek还可以优化27倍token，少吃白饭！", "魔法师風雪",
     "AI工具", "dsh-ops 压短工具输出可省 27 倍 token；顺带治好了雷厉大思考和乱操作导致的账单暴涨",
     "给 agent 加长任务时先看这类省 token 的方案"),
    ("BV1EPnG6DEJC", "大肥鱼成精了：它按自己的作息刷B站，不理它还会闹脾气", "花离渐至见条鱼",
     "AI工具", "六路看懂视频：封面/简介/字幕/弹幕/热评/抽帧；每天最多 @ 3 次",
     "设计自己的刷视频流程时参考"),
]


def main() -> int:
    con = sqlite3.connect(DB, timeout=10)
    con.execute(
        "CREATE TABLE IF NOT EXISTS knowledge ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL,"
        " bvid TEXT NOT NULL DEFAULT '', title TEXT NOT NULL DEFAULT '',"
        " owner TEXT NOT NULL DEFAULT '', topic TEXT NOT NULL DEFAULT '',"
        " points TEXT NOT NULL DEFAULT '', usage TEXT NOT NULL DEFAULT '')"
    )
    added = 0
    for bvid, title, owner, topic, points, usage in ROWS:
        if con.execute("SELECT 1 FROM knowledge WHERE bvid=?", (bvid,)).fetchone():
            continue
        con.execute(
            "INSERT INTO knowledge(ts, bvid, title, owner, topic, points, usage) VALUES (?,?,?,?,?,?,?)",
            (time.time(), bvid, title, owner, topic, points, usage))
        added += 1
    con.commit()
    rows = con.execute("SELECT topic, points FROM knowledge ORDER BY id DESC LIMIT 5").fetchall()
    print(f"added {added} | total:", con.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0])
    for t, p in rows:
        print(f"  [{t}] {p[:60]}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
