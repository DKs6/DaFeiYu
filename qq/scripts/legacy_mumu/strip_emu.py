"""Remove MuMu/emulator code blocks from the bili plugin (line ranges, 1-based inclusive)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "plugins" / "dafeiyu_bili" / "main.py"

# 先删靠后的块，避免行号位移
BLOCKS = [
    ("emu helpers", 1036, 1055),        # "# ---------- 模拟器 ----------" 到 _emu_dynamic 结束
    ("check_replies + 查回复", 948, 1035),
]


def main() -> int:
    lines = io.open(P, encoding="utf-8").read().split("\n")
    for name, start, end in sorted(BLOCKS, key=lambda b: -b[1]):
        removed = lines[start - 1:end]
        head = removed[0][:40] if removed else ""
        tail = removed[-1][:40] if removed else ""
        print(f"remove {name}: lines {start}-{end} ({len(removed)}) | {head!r} .. {tail!r}")
        del lines[start - 1:end]
    io.open(P, "w", encoding="utf-8").write("\n".join(lines))
    print("remaining lines:", len(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
