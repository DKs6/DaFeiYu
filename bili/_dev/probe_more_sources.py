"""探测：每周必看详情 / 相关推荐 / 分区排行榜可用性。"""
from __future__ import annotations

import json
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HEAD = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Referer": "https://www.bilibili.com/"}


def get(url: str) -> dict:
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=20))


def main() -> int:
    d = get("https://api.bilibili.com/x/web-interface/popular/series/list")
    items = (d.get("data") or {}).get("list") or []
    print("每周必看期数:", len(items))
    if items:
        num = items[0].get("number")
        w = get(f"https://api.bilibili.com/x/web-interface/popular/series/one?number={num}")
        wd = w.get("data") or {}
        print("  第", num, "期 keys:", list(wd)[:6])
        for key in ("list", "archives"):
            arr = wd.get(key) or []
            if arr:
                print("  ", key, len(arr), "示例:", (arr[0].get("title") or arr[0].get("name") or "")[:36])
                break

    r = get("https://api.bilibili.com/x/web-interface/archive/related?bvid=BV1GJ411x7h7")
    data = r.get("data") or []
    print("相关推荐 code:", r.get("code"), "条数:", len(data))
    for it in data[:3]:
        print("   ", (it.get("title") or "")[:40], "|", (it.get("tname") or ""))

    for rid in (1, 4, 36, 188, 231, 217):
        rr = get(f"https://api.bilibili.com/x/web-interface/ranking/v2?rid={rid}&type=all")
        arr = (rr.get("data") or {}).get("list") or []
        print(f"  榜单 rid={rid}: {len(arr)} 条 |", (arr[0].get("title") or "")[:28] if arr else "-")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
