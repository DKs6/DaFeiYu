"""Scroll her tab two screens and show what's visible (the pick pool)."""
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
    bili_web.js("location.href='https://www.bilibili.com/#dafeiyu'; 'ok'")
    time.sleep(6)
    st = bili_web.scroll_feed(2)
    vis = [i for i in st["items"] if i.get("visible")]
    print(f"y={st['y']} cards={len(st['items'])} visible={len(vis)}")
    for i in vis[:5]:
        print("  ", i["bvid"], i["title"][:36])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
