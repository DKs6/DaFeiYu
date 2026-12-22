"""Unit-check the reply splitter on real chat lines."""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_human" / "main.py"

spec = importlib.util.spec_from_file_location("human", PLUGIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

SPLIT_RE = mod.SPLIT_RE
CJK = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")


def split(text: str) -> list[str]:
    parts = [p.strip() for p in SPLIT_RE.split(text) if p and p.strip()]
    cleaned, prefix = [], ""
    for p in parts:
        if not CJK.search(p):
            prefix += p
            continue
        cleaned.append(prefix + p)
        prefix = ""
    if prefix and cleaned:
        cleaned[-1] += prefix
    return cleaned


CASES = [
    "……嗯。老公。这下满意了吧",
    "你就不能自己过来。非要我开口说想你。",
    "嗯",
    "今天没什么事，我就是有点困。",
    "……",
]


for c in CASES:
    parts = split(c)
    print(f"{c!r}\n  -> {len(parts)} 条: {parts}")
