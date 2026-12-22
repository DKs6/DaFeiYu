"""Probe bilibili feed endpoints that work without login cookies."""
from __future__ import annotations

import json
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126"
URLS = {
    "popular": "https://api.bilibili.com/x/web-interface/popular?ps=20&pn=1",
    "ranking_old": "https://api.bilibili.com/x/web-interface/ranking?rid=0&day=3",
    "ranking_v2": "https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all",
    "region_dynamic": "https://api.bilibili.com/x/web-interface/dynamic/region?ps=20&rid=1",
}


def main() -> int:
    for name, url in URLS.items():
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
            payload = data.get("data") or {}
            items = payload.get("list") or payload.get("archives") or []
            title = items[0].get("title", "")[:34] if items else ""
            print(f"{name:16s} code={data.get('code')} items={len(items)} {title}")
        except Exception as exc:  # noqa: BLE001
            print(f"{name:16s} FAIL {type(exc).__name__} {str(exc)[:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
