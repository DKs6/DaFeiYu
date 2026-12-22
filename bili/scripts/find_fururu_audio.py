"""Search B站 for 弗洛洛 voice-compilation videos (WBI-signed search)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402


def search(keyword: str, limit: int = 12) -> list[dict]:
    params = {
        "search_type": "video",
        "keyword": keyword,
        "page": 1,
        "order": "click",
        "duration": 0,
        "web_location": 1430654,
    }
    data = bili_api.wbi_get("/x/web-interface/wbi/search/type", params)
    raw = (data.get("data") or {}).get("result") or []
    out = []
    for it in raw[:limit]:
        out.append({
            "bvid": it.get("bvid", ""),
            "title": (it.get("title") or "").replace('<em class="keyword">', "").replace("</em>", ""),
            "author": it.get("author", ""),
            "play": it.get("play", 0),
            "duration": it.get("duration", ""),
            "pubdate": it.get("pubdate", 0),
        })
    return out


def main(argv: list[str]) -> int:
    kws = argv or ["弗洛洛 语音", "弗洛洛 语音合集", "鸣潮 弗洛洛 台词"]
    seen = set()
    for kw in kws:
        print(f"\n== {kw} ==")
        try:
            rows = search(kw)
        except Exception as exc:  # noqa: BLE001
            print("  搜索失败:", exc)
            continue
        for r in rows:
            if r["bvid"] in seen:
                continue
            seen.add(r["bvid"])
            print(f"  {r['bvid']}  {r['duration']:>6s}  播放{r['play']:>8}  {r['title'][:44]}  ← {r['author']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
