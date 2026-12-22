"""调整发现流的来源权重与内容过滤。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
FEED = ROOT / "bili" / "plugin" / "parts" / "feed.py"

PAIRS = [
    ('weights = {"ranking": 0.40, "related": 0.30, "popular": 0.20, "precious": 0.10}',
     'weights = {"ranking": 0.45, "related": 0.35, "popular": 0.10, "precious": 0.10}'),
    ('''                    seed = self.cfg.get("last_bvid") or ""
                    if not seed:
                        data = self._get("https://api.bilibili.com/x/web-interface/popular"
                                         "?ps=10&pn=1")
                        raw = (data.get("data") or {}).get("list") or []
                        seed = raw[0].get("bvid") if raw else ""
                    if seed:''',
     '''                    seed = self.cfg.get("last_bvid") or ""
                    if seed:'''),
    ('''        skip_topics = set(self.cfg.get("discover_skip_topics") or ["资讯", "热点"])
        return [v for v in pool if v.get("topic") not in skip_topics]''',
     '''        skip_topics = set(self.cfg.get("discover_skip_topics") or ["资讯", "热点", "日常"])
        block = self.cfg.get("discover_block_words") or [
            "政治", "大选", "涉华", "辱华", "封杀", "去世", "死亡", "枪击", "战争"]
        return [v for v in pool
                if v.get("topic") not in skip_topics
                and not any(w and w in v.get("title", "") for w in block)]'''),
]


def main() -> int:
    text = FEED.read_text(encoding="utf-8")
    for old, new in PAIRS:
        if old not in text:
            print("没找到片段:", old.splitlines()[0][:40])
            return 2
        text = text.replace(old, new)
    FEED.write_text(text, encoding="utf-8")
    print("发现流参数已调整")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
