"""Check cookies stored in our dedicated Edge profile (for API fallback)."""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROF = Path(os.environ["LOCALAPPDATA"]) / "DaFeiYu" / "bili_profile"
DB = PROF / "Default" / "Network" / "Cookies"


def main() -> int:
    print("profile:", PROF)
    print("cookie db:", DB.exists())
    if not DB.exists():
        return 1
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT host_key, name, length(encrypted_value), substr(encrypted_value,1,3)"
        " FROM cookies WHERE host_key LIKE '%bilibili%'"
    ).fetchall()
    print("bili cookies:", len(rows))
    for host, name, size, prefix in rows[:12]:
        print(f"  {host:24s} {name:18s} {size:4d}B prefix={prefix!r}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
