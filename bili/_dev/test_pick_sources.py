"""测 _pick_video 的来源分布（离线，不打浏览器）。"""
from __future__ import annotations

import collections
import json
import logging
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BILI = Path(__file__).resolve().parents[1]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
logger = logging.getLogger("t")
logging.basicConfig(level=logging.WARNING, format="%(message)s")

ns = {"__name__": "feedtest", "logger": logger, "UA": UA, "random": random,
      "time": time, "json": json, "re": re, "urllib": urllib,
      "__builtins__": __builtins__}
exec(compile((BILI / "plugin" / "parts" / "feed.py").read_text(encoding="utf-8"),
             "feed.py", "exec"), ns)


class Dummy(ns["FeedMixin"]):
    def __init__(self, web: bool) -> None:
        self.cfg = {"dedupe_days": 7, "seen": {}, "recent_topics": [], "diversity_window": 3,
                    "discover_enabled": True, "discover_probability": 0.45,
                    "discover_search_enabled": True, "discover_search_probability": 0.2,
                    "feed_mode": True, "feed_probability": 0.3, "owner_fav_enabled": False,
                    "last_bvid": "", "min_pubdate_year": 0}
        self._web = web

    def _save_cfg(self) -> None:
        pass

    def _web_ready(self) -> bool:
        return self._web

    def _prefs(self) -> dict:
        return {"AI": 0.8}

    def _search_videos(self, keyword: str) -> list[dict]:
        return [{"bvid": f"BVsearch{random.randint(1000, 9999)}", "title": f"搜索：{keyword}",
                 "owner": {"name": "x"}, "desc": "", "aid": 0, "pubdate": 0}]

    def _pick_video_feed(self) -> dict:
        return {"bvid": f"BVfeed{random.randint(1000, 9999)}", "title": "推荐流视频",
                "owner": {"name": "x"}, "desc": "", "aid": 0, "pubdate": 0, "keyword": ""}

    @staticmethod
    def _get(url: str) -> dict:
        req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                  "Referer": "https://www.bilibili.com/"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.load(resp)


def run(web: bool, n: int) -> None:
    d = Dummy(web)
    counter = collections.Counter()
    for _ in range(n):
        v = d._pick_video()
        if not v:
            counter["（空）"] += 1
        elif v["bvid"].startswith("BVfeed"):
            counter["推荐流"] += 1
        elif v["bvid"].startswith("BVsearch"):
            counter["主题搜索"] += 1
        else:
            counter[v.get("source") or "其它"] += 1
    print(f"web={web}：{dict(counter)}")


def main() -> int:
    run(False, 20)
    run(True, 20)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
