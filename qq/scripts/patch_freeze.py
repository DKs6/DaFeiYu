"""Extend the write-freeze guard to likes/favourites and reply checks."""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "plugins" / "dafeiyu_bili" / "main.py"

PAIRS = [
    ('        if self.cfg.get("read_only"):\n            like = collect = False',
     '        if self.cfg.get("read_only") or self._writes_frozen():\n            like = collect = False'),
    ('        if self.cfg.get("read_only"):\n            logger.info("[bili] 只读模式，跳过回复巡检")',
     '        if self.cfg.get("read_only") or self._writes_frozen():\n'
     '            logger.info("[bili] 只读/冻结中，跳过回复巡检")'),
]


def main() -> int:
    s = io.open(P, encoding="utf-8").read()
    for old, new in PAIRS:
        n = s.count(old)
        s = s.replace(old, new)
        print(f"{n}x {old.strip()[:40]}")
    io.open(P, "w", encoding="utf-8").write(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
