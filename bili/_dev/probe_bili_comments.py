"""Check that the comment API returns data for a given aid/bvid."""
from __future__ import annotations

import json
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126"


def main(bvid: str) -> int:
    headers = {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}
    view = json.load(urllib.request.urlopen(
        urllib.request.Request(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}", headers=headers),
        timeout=20))
    aid = view["data"]["aid"]
    print("aid", aid, "|", view["data"]["title"][:40])
    url = f"https://api.bilibili.com/x/v2/reply?type=1&oid={aid}&sort=2&ps=5"
    data = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20))
    replies = (data.get("data") or {}).get("replies") or []
    print("comments:", len(replies))
    for r in replies[:3]:
        print("  -", r["content"]["message"][:60].replace("\n", " "))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "BV1pMJv6WEmr"))
