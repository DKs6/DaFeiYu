"""Check list-literal unwrapping + sentence splitting on the reported case."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_human" / "main.py"

spec = importlib.util.spec_from_file_location("human", PLUGIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
H = mod.Humanize

RAW = "['有点卡。滑一下要等一下，', '评论区加载得慢半拍。']"
print("raw      :", RAW)
parts = H.unwrap_list(RAW)
print("unwrapped:", parts)
if parts:
    joined = "".join(parts)
    print("stripped :", repr(H.strip_tail(joined)))
print("plain    :", H.unwrap_list("正常一句话。"))
print("numbers  :", H.unwrap_list("[1,2]"))
