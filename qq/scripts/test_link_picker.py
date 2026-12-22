"""Quick test for dafeiyu_linkreader's URL picker (card JSON vs icon vs plain text)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_linkreader" / "main.py"

spec = importlib.util.spec_from_file_location("linkreader", PLUGIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

card = json.dumps({
    "app": "com.tencent.structmsg",
    "meta": {"news": {
        "jumpUrl": "https://b23.tv/abc123",
        "preview": "https://open.gtimg.cn/open/app_icon/00/95/17/76/x.png",
    }},
}, ensure_ascii=False)

print("card  ->", mod.pick_content_url(card))
print("icon  ->", repr(mod.pick_content_url("https://open.gtimg.cn/open/app_icon/00/95/17/76/100_m.png?t=1")))
print("plain ->", mod.pick_content_url("看看这个 https://www.bilibili.com/video/BV1UEnJ6WEs9 好笑"))
print("douyin->", mod.pick_content_url("https://v.douyin.com/iRxxxx/"))
