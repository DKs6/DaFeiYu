"""探测 B站 公共接口（不带 cookie）能不能用，用于扩宽选片来源。"""
from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEAD = {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}


def get(url: str):
    req = urllib.request.Request(url, headers=HEAD)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def show(name: str, url: str, pick):
    try:
        data = get(url)
        items = pick(data)
        print(f"{name}: code={data.get('code')} 条数={len(items)}")
        for it in items[:3]:
            print("   ", (it.get("title") or "")[:40])
    except Exception as exc:  # noqa: BLE001
        print(f"{name}: 失败 {str(exc)[:100]}")


def main() -> int:
    show("综合热门", "https://api.bilibili.com/x/web-interface/popular?ps=20&pn=1",
         lambda d: (d.get("data") or {}).get("list") or [])
    show("排行榜-科技", "https://api.bilibili.com/x/web-interface/ranking/v2?rid=36&type=all",
         lambda d: (d.get("data") or {}).get("list") or [])
    show("每周必看列表", "https://api.bilibili.com/x/web-interface/popular/series/list",
         lambda d: (d.get("data") or {}).get("list") or [])
    show("入站必刷", "https://api.bilibili.com/x/web-interface/popular/precious?page_size=20&page=1",
         lambda d: (d.get("data") or {}).get("list") or [])
    show("搜索-纪录片", "https://api.bilibili.com/x/web-interface/search/type"
         "?search_type=video&order=pubdate&keyword=" + urllib.parse.quote("纪录片"),
         lambda d: (d.get("data") or {}).get("result") or [])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
