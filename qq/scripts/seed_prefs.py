"""Seed 大肥鱼's initial taste profile (she starts with opinions, then drifts)."""
from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = Path(__file__).resolve().parent.parent.parent / "self" / "memory" / "memory.db"

SEED = {
    "AI与技术": 2.5,
    "猫与动物": 2.0,
    "手工与修理": 1.5,
    "美食": 1.5,
    "音乐": 1.0,
    "知识科普": 0.8,
    "二次元": 0.5,
    "生活日常": 0.3,
    "游戏": 0.2,
    "鬼畜与梗": -0.8,
    "营销与广告": -3.0,
}


def main() -> int:
    con = sqlite3.connect(DB, timeout=10)
    con.execute("CREATE TABLE IF NOT EXISTS prefs (topic TEXT PRIMARY KEY,"
                " score REAL NOT NULL DEFAULT 0, updated_at REAL NOT NULL DEFAULT 0)")
    for topic, score in SEED.items():
        con.execute(
            "INSERT INTO prefs(topic, score, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(topic) DO NOTHING",
            (topic, score, time.time()),
        )
    con.commit()
    for row in con.execute("SELECT topic, score FROM prefs ORDER BY score DESC"):
        print(f"  {row[0]:12s} {row[1]:+.1f}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
