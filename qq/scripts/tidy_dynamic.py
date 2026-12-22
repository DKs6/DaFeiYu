"""Tidy plugin header/docstring and drop the obsolete dynamic switches."""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "plugins" / "dafeiyu_bili" / "main.py"

REPL = [
    ("3. 发动态：post_dynamic=true，按 dynamic_probability 的概率发。",
     "3. 发动态：只发每天那本日记，评论内容不再转成动态。"),
    ('        "post_dynamic": True,\n', ""),
    ('        "dynamic_probability": 0.3,\n', ""),
]


def main() -> int:
    s = io.open(P, encoding="utf-8").read()
    for old, new in REPL:
        n = s.count(old)
        if n:
            s = s.replace(old, new)
        print(f"{n}x {old.strip()[:40]}")
    io.open(P, "w", encoding="utf-8").write(s)
    print("post_dynamic left:", s.count("post_dynamic"), "| dynamic_probability left:", s.count("dynamic_probability"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
