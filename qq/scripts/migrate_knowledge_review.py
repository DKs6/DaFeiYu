"""Migrate knowledge table for spaced repetition and show the schedule."""
from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = Path(__file__).resolve().parent.parent.parent / "self" / "memory" / "memory.db"
DAYS = [1, 3, 7, 30]


def main() -> int:
    con = sqlite3.connect(DB, timeout=10)
    cols = {r[1] for r in con.execute("PRAGMA table_info(knowledge)")}
    for col, ddl in (
        ("stage", "ALTER TABLE knowledge ADD COLUMN stage INTEGER NOT NULL DEFAULT 0"),
        ("next_review_ts", "ALTER TABLE knowledge ADD COLUMN next_review_ts REAL NOT NULL DEFAULT 0"),
    ):
        if col not in cols:
            con.execute(ddl)
            print("added column", col)
    # 已有的知识按 1 天后复习起步
    n = con.execute("UPDATE knowledge SET next_review_ts = ts + 86400 WHERE next_review_ts = 0").rowcount
    con.commit()
    print(f"排期 {n} 条")
    for tid, topic, points, stage, nxt in con.execute(
            "SELECT id, topic, points, stage, next_review_ts FROM knowledge ORDER BY next_review_ts"):
        at = time.strftime("%m-%d %H:%M", time.localtime(nxt))
        print(f"  #{tid} [{topic}] {points[:30]} | 第{stage + 1}次 {at}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
