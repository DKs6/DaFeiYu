"""Simulate two consecutive feed picks to prove it keeps moving down and doesn't repeat."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_web  # noqa: E402

CFG = QQ_ROOT / "astrbot" / "data" / "plugin_data" / "dafeiyu_bili" / "config.json"


def pick(seen: set[str], y: int) -> tuple[dict | None, int]:
    if bili_web.is_video_page():
        bili_web.open_home()
        time.sleep(4)
    bili_web.scroll_to(y)
    st = bili_web.scroll_until_new(seen, max_rounds=6)
    items = st.get("items") or []
    pool = [i for i in items if i["bvid"] not in seen and i.get("title")]
    vis = [i for i in pool if i.get("visible")]
    pick_from = vis or pool
    if not pick_from:
        return None, int(st.get("y") or y)
    # 取第一个，模拟"看到就点"
    return pick_from[0], int(st.get("y") or y)


def main() -> int:
    cfg = json.loads(CFG.read_text(encoding="utf-8-sig"))
    seen = set((cfg.get("seen") or {}).keys()) if isinstance(cfg.get("seen"), dict) else set()
    y = int(cfg.get("feed_y") or 0)
    print(f"起点 y={y}，已看 {len(seen)} 个")
    for i in range(3):
        item, y = pick(seen, y)
        if not item:
            print(f"第 {i + 1} 次：没有新卡片")
            break
        print(f"第 {i + 1} 次：{item['bvid']} {item['title'][:34]}  (y={y})")
        seen.add(item["bvid"])
        time.sleep(1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
