"""Prove open_home() really leaves a video page and lands on the feed."""
from __future__ import annotations

import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_web  # noqa: E402


def main() -> int:
    bili_web.js("location.href='https://www.bilibili.com/video/BV1ednc6jE3j/'; 'ok'")
    time.sleep(6)
    print("现在:", bili_web.page_path(), "| video page:", bili_web.is_video_page())

    t0 = time.time()
    ok = bili_web.open_home()
    print(f"open_home -> {ok} 用时 {time.time() - t0:.1f}s | 现在: {bili_web.page_path()}")

    st = bili_web.scroll_feed(1)
    print(f"滑一屏：y={st['y']} cards={len(st['items'])}")
    for it in [i for i in st["items"] if i["visible"]][:3]:
        print("  ", it["bvid"], it["title"][:34])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
