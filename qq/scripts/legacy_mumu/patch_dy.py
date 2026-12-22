"""Patch bili_ui y-thresholds to scale with screen resolution."""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "scripts" / "bili_ui.py"

PAIRS = [
    ('and n["bounds"][1] > 900', 'and n["bounds"][1] > _dy(900)'),
    ('if len(t) >= 8 and n["bounds"][1] > 700', 'if len(t) >= 8 and n["bounds"][1] > _dy(700)'),
    ('and n["bounds"][1] > 600]', 'and n["bounds"][1] > _dy(600)]'),
    ('if y1 > 1740 and y2 <= 1920', 'if y1 > _dy(1740) and y2 <= _dy(1925)'),
]


def main() -> int:
    s = io.open(P, encoding="utf-8").read()
    for old, new in PAIRS:
        n = s.count(old)
        s = s.replace(old, new)
        print(f"{n}x {old[:44]}")
    io.open(P, "w", encoding="utf-8").write(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
