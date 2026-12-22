"""Check that search+pubdate filtering leaves 2026+ videos."""
from __future__ import annotations

import datetime
import json
import sys
import time
import urllib.parse
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126"


def main(keyword: str, year: int = 2026) -> int:
    url = ("https://api.bilibili.com/x/web-interface/search/type"
           f"?search_type=video&order=pubdate&keyword={urllib.parse.quote(keyword)}")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    items = (data.get("data") or {}).get("result") or []
    min_ts = time.mktime(datetime.date(year, 1, 1).timetuple())
    kept = [i for i in items if (i.get("pubdate") or 0) >= min_ts]
    print(f"keyword={keyword} total={len(items)} kept(>={year})={len(kept)}")
    for i in kept[:5]:
        ts = i.get("pubdate")
        day = datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else "?"
        print(f"  {day}  {i.get('bvid')}  {i.get('title', '')[:34]}")
    if not kept:
        print("  最近日期样例：", [datetime.datetime.fromtimestamp(i.get('pubdate', 0)).strftime('%Y-%m-%d')
                                   for i in items[:5] if i.get("pubdate")])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "asoul"))
