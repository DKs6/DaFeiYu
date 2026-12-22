"""Set reply-check interval defaults to 5 minutes in the bili plugin."""
from __future__ import annotations

import io
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "plugins" / "dafeiyu_bili" / "main.py"


def main() -> int:
    s = io.open(P, encoding="utf-8").read()
    s = s.replace('"reply_check_minutes": 30', '"reply_check_minutes": 5')
    s = s.replace('self.cfg.get("reply_check_minutes", 30)', 'self.cfg.get("reply_check_minutes", 5)')
    io.open(P, "w", encoding="utf-8").write(s)
    hits = [ln for ln in s.splitlines() if "reply_check_minutes" in ln]
    for h in hits:
        print(h.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
