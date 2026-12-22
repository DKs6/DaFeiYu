"""Verify the dedicated #dafeiyu tab: create it, load home feed, scroll for new cards."""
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
    print("cdp:", bili_web.cdp_alive())
    tab = bili_web.ensure_tab()
    print("her tab:", (tab or {}).get("url"))
    print("tabs now:", [t.get("url", "")[:60] for t in bili_web.targets()])
    print("her page url:", bili_web.js("location.href"))
    time.sleep(6)
    st = bili_web.page_state()
    print(f"cards={len(st['items'])} y={st['y']} h={st['h']}")
    for _ in range(4):
        bili_web.scroll_by(1000)
        time.sleep(2)
        st = bili_web.page_state()
        print(f"  y={st['y']} h={st['h']} cards={len(st['items'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
