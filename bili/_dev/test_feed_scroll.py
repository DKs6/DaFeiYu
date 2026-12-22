"""Try the home-feed scrolling helpers."""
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
    print("cdp:", bili_web.cdp_alive(), "| on video page:", bili_web.is_video_page())
    bili_web.js("location.href='https://www.bilibili.com'; 'ok'")
    time.sleep(7)
    st = bili_web.page_state()
    print(f"home cards: {len(st['items'])} | y={st['y']} h={st['h']}")
    for it in st["items"][:4]:
        print("  ", it["bvid"], it["title"][:34], "| y", it["y"], "vis", it["visible"])

    st = bili_web.scroll_feed(2)
    print(f"after scroll: cards={len(st['items'])} y={st['y']}")
    for it in st["items"][:6]:
        print("  ", it["bvid"], it["title"][:34], "| y", it["y"], "vis", it["visible"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
