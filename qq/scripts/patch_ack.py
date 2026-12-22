"""Switch the three ack call sites to the live (LLM) version."""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "plugins" / "dafeiyu_bili" / "main.py"

PAIRS = [
    ('yield event.plain_result(self._ack_line() if started else "已经在刷了")',
     'yield event.plain_result((await self._ack_line_live()) if started else "已经在刷了")'),
    ('yield event.plain_result(self._ack_line())',
     'yield event.plain_result(await self._ack_line_live())'),
    ('MessageChain([Plain(self._ack_line())]),',
     'MessageChain([Plain(await self._ack_line_live())]),'),
]


def main() -> int:
    s = io.open(P, encoding="utf-8").read()
    for old, new in PAIRS:
        n = s.count(old)
        s = s.replace(old, new)
        print(f"{n}x {old[:55]}")
    io.open(P, "w", encoding="utf-8").write(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
