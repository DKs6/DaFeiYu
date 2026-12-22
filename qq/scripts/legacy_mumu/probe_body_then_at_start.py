"""Test: body first, cursor to start, then insert the @ mention at the beginning."""
from __future__ import annotations

import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import bili_ui  # noqa: E402
from phone import shell, tap, type_text  # noqa: E402

MENTION = "云烟漫天ing"
BODY = "这段讲得挺清楚的，看完有点想去看原片。"


def edit_text() -> str:
    for n in bili_ui.dump_nodes():
        if n["cls"].endswith("EditText"):
            return n["text"]
    return "<none>"


def main() -> int:
    bili_ui.open_video("BV1UEnJ6WEs9")
    time.sleep(2)
    bili_ui.open_comments()
    time.sleep(2)
    nodes = bili_ui.dump_nodes()
    bar = None
    for n in nodes:
        x1, y1, x2, y2 = n["bounds"]
        if y1 > 1740 and y2 <= 1920 and n["text"].strip() and (y2 - y1) < 140:
            bar = n
            break
    tap(*bar["center"])
    time.sleep(2)
    type_text(BODY)
    time.sleep(2)
    print("1 body      :", repr(edit_text()))

    shell("input keyevent KEYCODE_MOVE_HOME")
    time.sleep(0.8)
    tap(400, 1790)
    time.sleep(2)
    print("2 @ icon    :", repr(edit_text()))

    type_text(MENTION)
    time.sleep(2.5)
    cand = (bili_ui.find(bili_ui.dump_nodes(), desc="提及用户候选", contains=True)
            or bili_ui.find(bili_ui.dump_nodes(), text=MENTION))
    if cand:
        tap(*cand["center"])
        time.sleep(2)
    print("3 candidate :", repr(edit_text()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
