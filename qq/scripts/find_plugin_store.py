"""Find where AstrBot stores plugin configs (to disable the parser properly)."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "data_v4.db"


def main() -> int:
    con = sqlite3.connect(DB)
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    print("tables:", tables)
    for t in tables:
        cols = [c[1] for c in con.execute(f"PRAGMA table_info({t})")]
        if any("plugin" in c.lower() for c in cols) or "plugin" in t.lower():
            print(f"\n== {t} :: {cols}")
            for row in con.execute(f"SELECT * FROM {t} LIMIT 5"):
                print("  ", str(row)[:200])
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
