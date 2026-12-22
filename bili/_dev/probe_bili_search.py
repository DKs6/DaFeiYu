"""Probe bilibili search endpoints (keyword filtering needs one of these)."""
from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126"


def get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def main(keyword: str) -> int:
    kw = urllib.parse.quote(keyword)
    for name, url in {
        "search/type": f"https://api.bilibili.com/x/web-interface/search/type?search_type=video&keyword={kw}",
        "search/all/v2": f"https://api.bilibili.com/x/web-interface/search/all/v2?keyword={kw}",
    }.items():
        try:
            data = get(url)
            payload = data.get("data") or {}
            result = payload.get("result") or []
            if isinstance(result, list) and result and isinstance(result[0], dict) and "data" in result[0]:
                result = result[0]["data"]
            print(f"{name:16s} code={data.get('code')} items={len(result)}")
            for item in result[:3]:
                print("   -", item.get("bvid"), item.get("title", "")[:40].replace("<em class=\"keyword\">", "").replace("</em>", ""))
        except Exception as exc:  # noqa: BLE001
            print(f"{name:16s} FAIL {type(exc).__name__} {str(exc)[:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "大肥鱼"))
