"""Audit her past comments against the anti-formula detector."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
DB = QQ_ROOT.parent / "self" / "memory" / "memory.db"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_style  # noqa: E402


def main() -> int:
    con = sqlite3.connect(DB)
    rows = con.execute(
        "SELECT text FROM events WHERE kind='bili' AND text LIKE '%留了评论：%' ORDER BY id DESC LIMIT 12"
    ).fetchall()
    con.close()
    hit_n = 0
    print(f"检查 {len(rows)} 条历史评论：")
    for (text,) in rows:
        body = text.split("留了评论：", 1)[-1]
        hits = bili_style.check(body)
        if hits:
            hit_n += 1
            print(f"  ✗ {hits[:2]} ← {body[:44]}")
        else:
            print(f"  ✓ {body[:44]}")
    print(f"\n命中 {hit_n}/{len(rows)} 条八股")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
