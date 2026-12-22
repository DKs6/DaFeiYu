"""给 bili_api 的写操作加账号守卫：只允许在「大肥鱼」账号下发出去。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parents[2] / "bili" / "scripts" / "bili_api.py"

# 每个写函数开头插一段守卫
TARGETS = {
    "def like(": '    if (g := _guard()):\n        return g\n',
    "def fav(": '    if (g := _guard()):\n        return g\n',
    "def comment(": '    if (g := _guard()):\n        return g\n',
    "def comment_opus(": '    if (g := _guard()):\n        return g\n',
    "def reply_to_comment(": '    if (g := _guard()):\n        return g\n',
    "def post_dynamic(": '    if (g := _guard()):\n        return g\n',
    "def del_dynamic(": '    if (g := _guard()):\n        return g\n',
    "def del_comment(": '    if (g := _guard()):\n        return g\n',
}

MARK = "# --- account guard ---"


def main() -> int:
    text = P.read_text(encoding="utf-8")
    if MARK in text:
        print("已经加过守卫")
        return 0
    lines = text.splitlines()
    out = []
    inserted = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        # 找到函数定义行
        m = re.match(r"^def (\w+)\(", line)
        if m and f"def {m.group(1)}(" in TARGETS:
            # 复制签名直到冒号结束
            while not out[-1].rstrip().endswith(":"):
                i += 1
                out.append(lines[i])
            out.append(f"    {MARK}")
            out.append(TARGETS[f"def {m.group(1)}("].rstrip())
            inserted += 1
        i += 1
    P.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"插入守卫 {inserted} 处")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
