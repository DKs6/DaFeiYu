"""List every subtitle track of a video and show which one is real speech."""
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


def fetch(url: str) -> dict:
    if url.startswith("//"):
        url = "https:" + url
    req = urllib.request.Request(url, headers={"User-Agent": bili_api.UA,
                                               "Referer": "https://www.bilibili.com/"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=20) as resp:
        return json.load(resp)


def main(bvid: str) -> int:
    v = (bili_api._open(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}").get("data") or {})
    cid = int(v.get("cid") or 0)
    data = bili_api._open(f"https://api.bilibili.com/x/player/v2?bvid={bvid}&cid={cid}")
    subs = ((data.get("data") or {}).get("subtitle") or {}).get("subtitles") or []
    print(f"{len(subs)} 条字幕轨")
    for i, s in enumerate(subs):
        body = fetch(s.get("subtitle_url") or "").get("body") or []
        text = "".join(seg.get("content", "") for seg in body)
        print(f"\n[{i}] lan={s.get('lan')} lan_doc={s.get('lan_doc')} 段数={len(body)} 字数={len(text)}")
        print("   前 160 字:", text[:160])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "BV1fxni6XEwD"))
