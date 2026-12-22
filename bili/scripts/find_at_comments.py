"""Find her recent @-prefixed comments and check their mention metadata."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402

HER_MID = "3747573596686905"
DB = QQ_ROOT.parent / "self" / "memory" / "memory.db"


def main() -> int:
    con = sqlite3.connect(DB)
    rows = con.execute(
        "SELECT ts, text FROM events WHERE kind='bili' AND text LIKE '%@云烟%' ORDER BY id DESC LIMIT 5"
    ).fetchall()
    con.close()
    print(f"{len(rows)} 条带 @ 的记录")
    for ts, text in rows:
        print("  ", text[:80])
    # 直接扫她最近评论过的视频，看她评论里的 members
    titles = [t for _, t in rows]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
