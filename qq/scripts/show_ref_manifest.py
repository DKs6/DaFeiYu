"""Dump the current candidate ref manifest (file, secs, score, prompt_text)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
M = ROOT / "docs" / "voice-ref-candidates2" / "manifest.json"


def main() -> int:
    rows = json.loads(M.read_text(encoding="utf-8"))
    print(f"{len(rows)} 条")
    for r in rows:
        print(f"  {r['file']:40s} {r['secs']}s  score={r.get('match_score')}  "
              f"{str(r.get('prompt_text',''))[:36]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
