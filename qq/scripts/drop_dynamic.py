"""Drop the unused bilibili_api helpers (_post_comment / _post_dynamic) and the old dynamic switch."""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "plugins" / "dafeiyu_bili" / "main.py"


def main() -> int:
    s = io.open(P, encoding="utf-8").read()

    start = s.find("    def _post_comment(self, aid: int, text: str) -> str:")
    end = s.find("    @filter.command", start)
    if start == -1 or end == -1:
        print("markers not found", start, end)
        return 1
    dropped = s[start:end]
    print(f"drop {len(dropped)} chars: {dropped.splitlines()[0].strip()[:50]}")
    s = s[:start] + s[end:]

    s = s.replace('        "post_dynamic": True,\n        "dynamic_probability": 0.3,\n', "")
    s = s.replace("3. 发动态：post_dynamic=true，按 dynamic_probability 的概率发。\n",
                  "3. 发动态：只发每天那本日记（post_diaries），评论不再转动态。\n")
    io.open(P, "w", encoding="utf-8").write(s)
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
