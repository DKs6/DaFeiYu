"""Verify tab reuse: navigate around a few times, tab count must stay stable."""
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


def count() -> int:
    return len(bili_web.targets())


def main() -> int:
    start = count()
    print(f"起始标签页: {start}")
    for bv in ("BV1ednc6jE3j", "BV1gFnw6CEse", "BV1iKp367EP3"):
        bili_web.navigate(f"https://www.bilibili.com/video/{bv}")
        time.sleep(3)
        tab = bili_web.ensure_tab()
        print(f"  打开 {bv} → 标签页 {count()} 个 | 她的 tab: {tab.get('id') if tab else None}")
    bili_web.open_home()
    print(f"回首页后标签页: {count()}（应该还是 {start}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
