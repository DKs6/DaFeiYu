"""Report bili plugin state: keywords, schedule flags, recent bili events."""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
CFG = QQ_ROOT / "astrbot" / "data" / "plugin_data" / "dafeiyu_bili" / "config.json"
DB = QQ_ROOT.parent / "self" / "memory" / "memory.db"


def main() -> int:
    c = json.loads(CFG.read_text(encoding="utf-8-sig"))
    print("keywords      :", c.get("keywords"))
    print("auto_schedule :", c.get("auto_schedule"))
    print("diary         :", c.get("diary_enabled"), "hour", c.get("diary_hour"),
          "| last:", c.get("last_diary_date"))
    print("seen count    :", len(c.get("seen") or []))

    con = sqlite3.connect(DB)
    rows = con.execute("SELECT ts, text FROM events WHERE kind='bili' ORDER BY id DESC LIMIT 6").fetchall()
    print(f"recent bili events: {len(rows)}")
    for ts, text in rows:
        print("  ", time.strftime("%m-%d %H:%M", time.localtime(ts)), text[:70])
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
