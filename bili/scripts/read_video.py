"""Read a video's material, including subtitles around a timestamp."""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402


def subtitle_segments(bvid: str, cid: int) -> list[dict]:
    data = bili_api._open(f"https://api.bilibili.com/x/player/v2?bvid={bvid}&cid={cid}")
    subs = ((data.get("data") or {}).get("subtitle") or {}).get("subtitles") or []
    if not subs:
        return []
    url = subs[0].get("subtitle_url") or ""
    if url.startswith("//"):
        url = "https:" + url
    req = urllib.request.Request(url, headers={"User-Agent": bili_api.UA,
                                               "Referer": "https://www.bilibili.com/"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=20) as resp:
        body = json.load(resp)
    return body.get("body") or []


def main(bvid: str, at: float = 198.7) -> int:
    v = (bili_api._open(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}").get("data") or {})
    print("标题:", v.get("title"))
    print("UP  :", (v.get("owner") or {}).get("name"))
    print("时长:", v.get("duration"), "秒")
    print("简介:", (v.get("desc") or "")[:600].replace("\n", " "))
    cid = int(v.get("cid") or 0)
    segs = subtitle_segments(bvid, cid)
    print(f"\n字幕段数: {len(segs)}")
    if segs:
        near = [s for s in segs if abs(float(s.get("from", 0)) - at) < 25]
        print(f"\n--- 约 {at}s 前后 ---")
        for s in near:
            print(f"  [{float(s.get('from', 0)):.1f}] {s.get('content', '')}")
        print("\n--- 开头 12 段 ---")
        for s in segs[:12]:
            print(f"  [{float(s.get('from', 0)):.1f}] {s.get('content', '')}")
        print("\n全文长度:", sum(len(s.get("content", "")) for s in segs))
    aid = int(v.get("aid") or 0)
    rep = bili_api._open(f"https://api.bilibili.com/x/v2/reply?type=1&oid={aid}&sort=2&ps=8")
    print("\n热评:")
    for r in ((rep.get("data") or {}).get("replies") or [])[:6]:
        print("  -", r["content"]["message"][:100].replace("\n", " "))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "BV1fxni6XEwD"))
