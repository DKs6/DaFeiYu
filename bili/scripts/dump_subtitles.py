"""Print every subtitle line of a video."""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402
import read_video  # noqa: E402


def main(bvid: str) -> int:
    v = (bili_api._open(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}").get("data") or {})
    segs = read_video.subtitle_segments(bvid, int(v.get("cid") or 0))
    for s in segs:
        print(f"[{float(s.get('from', 0)):.0f}] {s.get('content', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "BV1fxni6XEwD"))
