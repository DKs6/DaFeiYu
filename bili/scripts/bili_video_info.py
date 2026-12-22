"""Fetch a B站 video's metadata + top comments (public API, no login)."""
from __future__ import annotations

import json
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126 Safari/537.36"


def get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=20) as resp:
        return json.load(resp)


def main(bvid: str) -> int:
    info = get(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}")
    data = info.get("data") or {}
    print("title  :", data.get("title"))
    print("owner  :", (data.get("owner") or {}).get("name"))
    print("desc   :", (data.get("desc") or "")[:800])
    print("tname  :", data.get("tname"), "| 分区:", data.get("tid"))
    print("stat   :", {k: data.get("stat", {}).get(k) for k in ("view", "danmaku", "reply", "like", "favorite")})
    aid = data.get("aid")
    if aid:
        rep = get(f"https://api.bilibili.com/x/v2/reply?type=1&oid={aid}&sort=2&ps=10")
        replies = (rep.get("data") or {}).get("replies") or []
        print("\ntop comments:")
        for r in replies[:8]:
            print("  -", r["content"]["message"][:90].replace("\n", " "))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "BV1EPnG6DEJC"))
