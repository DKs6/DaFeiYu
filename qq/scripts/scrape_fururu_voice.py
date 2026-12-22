"""Scrape clean 弗洛洛 voice lines from wiki pages (game-extracted audio)."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "fururu_wiki"
PAGES = [
    "https://wutheringwaves.fandom.com/wiki/Phrolova/Voicelines/Chinese",
    "https://genshin-builds.com/cn/wuthering-waves/characters/phrolova/info",
]

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126"}


def find_audio(html: str) -> list[str]:
    urls = re.findall(r'https?://[^\s"\'<>\\]+?\.(?:mp3|ogg|wav|m4a|flac)', html)
    seen, out = set(), []
    for u in urls:
        u = u.replace("&amp;", "&")
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def main() -> int:
    for page in PAGES:
        print(f"\n== {page}")
        try:
            r = requests.get(page, timeout=30, headers=UA)
            print("  status", r.status_code, "| bytes", len(r.text))
        except Exception as exc:  # noqa: BLE001
            print("  请求失败:", exc)
            continue
        urls = find_audio(r.text)
        print(f"  音频链接 {len(urls)} 条")
        for u in urls[:10]:
            print("   ", u[:120])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
