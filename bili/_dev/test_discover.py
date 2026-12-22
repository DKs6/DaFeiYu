"""离线测多源发现：不启动 AstrBot，只跑 FeedMixin 的取候选逻辑。"""
from __future__ import annotations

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
logger = logging.getLogger("test")
logging.basicConfig(level=logging.INFO, format="%(message)s")

src = (BILI / "plugin" / "parts" / "feed.py").read_text(encoding="utf-8")
ns = {"__name__": "feedtest", "logger": logger, "UA": UA, "random": random,
      "time": time, "json": json, "re": re, "urllib": urllib,
      "__builtins__": __builtins__}
exec(compile(src, "feed.py", "exec"), ns)
FeedMixin = ns["FeedMixin"]


class Dummy(ns["FeedMixin"]):
    def __init__(self) -> None:
        self.cfg = {"dedupe_days": 7, "seen": {}, "recent_topics": [],
                    "diversity_window": 3, "last_bvid": ""}

    def _save_cfg(self) -> None:
        pass

    def _prefs(self) -> dict:
        return {"AI": 0.8, "纪录片": 0.5}

    def _search_videos(self, keyword: str) -> list[dict]:
        raise RuntimeError("离线测试没有浏览器")

    @staticmethod
    def _get(url: str) -> dict:
        req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                  "Referer": "https://www.bilibili.com/"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.load(resp)


def main() -> int:
    d = Dummy()
    for i in range(5):
        pool = d._discover_pool_api()
        topics = {}
        for v in pool:
            topics[v["source"]] = topics.get(v["source"], 0) + 1
        print(f"第{i + 1}次候选 {len(pool)} 条 | {topics}")
        for v in pool[:3]:
            print(f"   [{v['source']}/{v['topic']}] {v['title'][:38]}")
        picked = d._pick_discover()
        if picked:
            print(f"   → 选中 [{picked['source']}/{picked['topic']}] {picked['title'][:30]}")
    print("最近题材:", d.cfg.get("recent_topics"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
