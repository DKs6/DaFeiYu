"""Check huijiwiki 弗洛洛 page for embedded audio references."""
from __future__ import annotations

import re
import sys

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126"}
URL = "https://wuwa.huijiwiki.com/wiki/%E5%BC%97%E6%B4%9B%E6%B4%9B"


def main() -> int:
    r = requests.get(URL, timeout=30, headers=UA)
    h = r.text
    print("bytes:", len(h))
    for pat in (r"\.mp3", r"\.ogg", r"\.wav", r"语音", r"audio"):
        print(f"  {pat:8s} count={len(re.findall(pat, h, re.I))}")
    hits = re.findall(r"https?://[^\s\"'<>]+?\.(?:mp3|ogg|wav|m4a)", h, re.I)
    print("音频直链:", len(hits))
    for u in hits[:8]:
        print("   ", u[:120])
    # 看看有没有语音模板/文件引用
    files = re.findall(r"(?:File|文件):([^\|\]}\n]+?\.(?:mp3|ogg|wav))", h, re.I)
    print("文件引用:", len(files), files[:5])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
