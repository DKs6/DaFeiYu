"""Drop the trailing bilibili_api publish helpers (unused after switching to bili_api)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "plugins" / "dafeiyu_bili" / "main.py"


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    start = next((i for i, l in enumerate(lines) if "---------- 发布 ----------" in l), -1)
    if start == -1:
        print("marker not found")
        return 1
    block = lines[start:]
    print(f"removing {len(block)} lines starting at {start + 1}: {block[0].strip()[:40]}")
    del lines[start:]
    io.open(P, "w", encoding="utf-8").write("\n".join(lines).rstrip() + "\n")
    print("left", len(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
