"""Pull a bilibili video's subtitle (if any) and top comments, for reference."""
from __future__ import annotations

import json
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126"


def get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def main(bvid: str) -> int:
    view = get(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}")["data"]
    aid, cid = view["aid"], view["cid"]
    print("aid", aid, "cid", cid)
    player = get(f"https://api.bilibili.com/x/player/v2?aid={aid}&cid={cid}")
    subs = ((player.get("data") or {}).get("subtitle") or {}).get("subtitles") or []
    print("subtitles:", [(s.get("lan"), s.get("subtitle_url")) for s in subs])
    for s in subs[:1]:
        url = s["subtitle_url"]
        if url.startswith("//"):
            url = "https:" + url
        data = get(url)
        lines = [b.get("content", "") for b in data.get("body", [])]
        print("subtitle text:", " / ".join(lines)[:800])

    replies = get(f"https://api.bilibili.com/x/v2/reply?type=1&oid={aid}&sort=2&ps=10")
    for r in ((replies.get("data") or {}).get("replies") or [])[:8]:
        print("  -", r["content"]["message"][:100].replace("\n", " "))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
