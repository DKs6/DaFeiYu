"""Print the audition manifest in a readable table."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
M = ROOT / "docs" / "voice-audition" / "user_bvids" / "manifest.json"


def main() -> int:
    rows = json.loads(M.read_text(encoding="utf-8"))
    print(f"{len(rows)} 组：")
    for i, r in enumerate(rows, 1):
        print(f"  {i:02d}  {r['secs']}s  安静处{r['fill_db']}dB  {r['bvid']}  "
              f"{r['text'][:40]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
