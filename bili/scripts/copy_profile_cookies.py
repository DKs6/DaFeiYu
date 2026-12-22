"""Copy the Edge profile cookie DB into the workspace and list bilibili cookies."""
from __future__ import annotations

import os
import shutil
import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
SRC = Path(os.environ["LOCALAPPDATA"]) / "DaFeiYu" / "bili_profile" / "Default" / "Network" / "Cookies"
DST = ROOT / "cookies_copy.db"


def main() -> int:
    shutil.copy2(SRC, DST)
    print("copied", DST.stat().st_size, "bytes")
    con = sqlite3.connect(DST)
    rows = con.execute(
        "SELECT host_key, name, length(encrypted_value), substr(encrypted_value,1,3) "
        "FROM cookies WHERE host_key LIKE '%bilibili%'"
    ).fetchall()
    print("bili cookies:", len(rows))
    for host, name, size, prefix in rows[:12]:
        print(f"  {host:22s} {name:18s} {size:4d}B prefix={prefix!r}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
