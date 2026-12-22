"""Grab the videos' subtitle tracks and map candidate ref timings to exact lines."""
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
import read_video  # noqa: E402

BVIDS = ["BV1Js8Tz5EyX", "BV1wn8XzyEA4"]


def main() -> int:
    for bvid in BVIDS:
        v = (bili_api._open(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}").get("data") or {})
        print(f"\n== {bvid} | {v.get('title','?')[:44]} | {v.get('duration')}s")
        segs = read_video.subtitle_segments(bvid, int(v.get("cid") or 0))
        print(f"  字幕段: {len(segs)}")
        for s in segs[:6]:
            print(f"    [{float(s.get('from',0)):6.1f}-{float(s.get('to',0)):6.1f}] {s.get('content','')[:50]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
