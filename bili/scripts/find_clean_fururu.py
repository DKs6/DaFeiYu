"""Look for clean 弗洛洛 voice files on wiki pages and GitHub mirrors."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126"}
PAGES = [
    "https://wuwa.huijiwiki.com/wiki/%E5%BC%97%E6%B4%9B%E6%B4%9B",
    "https://wiki.biligame.com/mingchao/%E5%BC%97%E6%B4%9B%E6%B4%9B",
]


def inspect(url: str) -> None:
    print(f"\n== {url}")
    try:
        r = requests.get(url, timeout=30, headers=UA)
        print("  status", r.status_code, "| bytes", len(r.text))
    except Exception as exc:  # noqa: BLE001
        print("  失败:", exc)
        return
    html = r.text
    audio = re.findall(r'<audio[^>]+src="([^"]+)"', html, re.I)
    links = re.findall(r'href="([^"]+\.(?:mp3|ogg|wav|m4a))"', html, re.I)
    print("  <audio> 标签:", len(audio), "| 直链:", len(links))
    for u in (audio + links)[:8]:
        print("   ", u[:130])
    if not audio and not links:
        cand = re.findall(r'https?://[^\s"\'<>]+?(?:voice|audio|yuyin)[^\s"\'<>]*', html)[:8]
        print("  其他线索:", [c[:90] for c in cand])


def search_bili(keywords: list[str]) -> None:
    import bili_api

    for kw in keywords:
        print(f"\n== B站搜索：{kw}")
        try:
            data = bili_api.wbi_get("/x/web-interface/wbi/search/type", {
                "search_type": "video", "keyword": kw, "page": 1,
                "order": "click", "duration": 0, "web_location": 1430654})
            raw = (data.get("data") or {}).get("result") or []
            for it in raw[:8]:
                title = re.sub(r"<[^>]+>", "", it.get("title") or "")
                print(f"   {it.get('bvid')}  {it.get('duration'):>6s}  {title[:40]}")
        except Exception as exc:  # noqa: BLE001
            print("  失败:", exc)


def main() -> int:
    for p in PAGES:
        inspect(p)
    search_bili(["弗洛洛 语音包", "弗洛洛 全语音 无bgm", "Phrolova voice lines 中文"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
