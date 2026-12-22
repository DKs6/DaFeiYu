"""Migrate the knowledge table for history columns and show current state."""
from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = Path(__file__).resolve().parent.parent.parent / "self" / "memory" / "memory.db"


def main() -> int:
    con = sqlite3.connect(DB, timeout=10)
    cols = {r[1] for r in con.execute("PRAGMA table_info(knowledge)")}
    for col, ddl in (
        ("active", "ALTER TABLE knowledge ADD COLUMN active INTEGER NOT NULL DEFAULT 1"),
        ("superseded_by", "ALTER TABLE knowledge ADD COLUMN superseded_by INTEGER NOT NULL DEFAULT 0"),
        ("superseded_at", "ALTER TABLE knowledge ADD COLUMN superseded_at REAL NOT NULL DEFAULT 0"),
    ):
        if col not in cols:
            con.execute(ddl)
            print("added", col)
    con.commit()
    rows = con.execute(
        "SELECT id, topic, points, active FROM knowledge ORDER BY id DESC LIMIT 10").fetchall()
    print(f"知识 {len(rows)} 条（最新 10）:")
    for kid, topic, points, active in rows:
        print(f"  #{kid} [{'有效' if active else '旧'}] [{topic}] {points[:40]}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
