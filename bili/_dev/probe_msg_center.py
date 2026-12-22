"""Step-by-step probe of the B站 message center (to calibrate open_reply_list)."""
from __future__ import annotations

import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import bili_ui  # noqa: E402
from phone import shell, tap  # noqa: E402


def dump(label: str, limit: int = 18) -> None:
    nodes = bili_ui.dump_nodes()
    print(f"\n--- {label} ({len(nodes)} nodes)")
    shown = 0
    for n in nodes:
        text = n["text"] or n["desc"]
        if not text:
            continue
        print(f"  {n['cls'].split('.')[-1]:12s} {str(n['bounds']):22s} C={int(n['clickable'])} {text[:44]!r}")
        shown += 1
        if shown >= limit:
            break


def main() -> int:
    shell("input keyevent KEYCODE_HOME")
    time.sleep(1.5)
    shell("monkey -p tv.danmaku.bili -c android.intent.category.LAUNCHER 1")
    time.sleep(5)
    dump("after launch")

    # 找底部的「消息」入口（首页右上角）
    nodes = bili_ui.dump_nodes()
    msg = None
    for n in nodes:
        if "消息" in (n["desc"] + n["text"]):
            msg = n
            break
    print("\nmessage entry found:", msg["bounds"] if msg else None)
    if msg:
        tap(*msg["center"])
        time.sleep(3)
        dump("message center")

        nodes = bili_ui.dump_nodes()
        reply_card = None
        for n in nodes:
            if "回复与@" in (n["desc"] + n["text"]):
                reply_card = n
                break
        print("\nreply card found:", reply_card["bounds"] if reply_card else None)
        if reply_card:
            tap(*reply_card["center"])
            time.sleep(3)
            dump("reply list", limit=30)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
