"""Check whether scrolling the home feed loads new cards."""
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
    first = bili_web.page_state()
    known = {i["bvid"] for i in first["items"]}
    print(f"初始：{len(known)} 张 | y={first['y']} h={first['h']}")
    for step in range(1, 7):
        bili_web.scroll_by(900)
        time.sleep(1.8)
        st = bili_web.page_state()
        fresh = [i for i in st["items"] if i["bvid"] not in known]
        print(f"  滑 {step} 次: y={st['y']} h={st['h']} 卡片={len(st['items'])} 新增={len(fresh)}")
        for f in fresh[:3]:
            print("     +", f["bvid"], f["title"][:30])
        known |= {i["bvid"] for i in st["items"]}
        if st["y"] + st["vh"] >= st["h"] - 60:
            print("  到底了")
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
