"""Create the persona_proposals table ahead of the next AstrBot start."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = Path(__file__).resolve().parent.parent.parent / "self" / "memory" / "memory.db"


def main() -> int:
    con = sqlite3.connect(DB, timeout=10)
    con.execute(
        "CREATE TABLE IF NOT EXISTS persona_proposals ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL,"
        " original TEXT NOT NULL, proposed TEXT NOT NULL,"
        " reason TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'wait')"
    )
    con.commit()
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    print("tables:", tables)
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
