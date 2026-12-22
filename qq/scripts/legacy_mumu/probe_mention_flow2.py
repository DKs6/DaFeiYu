"""After inserting @, find a way to get the body text into the box."""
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


def edit_node():
    for n in bili_ui.dump_nodes():
        if n["cls"].endswith("EditText"):
            return n
    return None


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
    print("bar:", bar["bounds"] if bar else None)
    tap(*bar["center"])
    time.sleep(2)

    tap(400, 1790)
    time.sleep(2)
    type_text(MENTION)
    time.sleep(2.5)
    cand = (bili_ui.find(bili_ui.dump_nodes(), desc="提及用户候选", contains=True)
            or bili_ui.find(bili_ui.dump_nodes(), text=MENTION))
    print("cand:", cand["bounds"] if cand else None)
    if cand:
        tap(*cand["center"])
        time.sleep(2)

    e = edit_node()
    print("after select: bounds=", e["bounds"] if e else None, "text=", e["text"] if e else None)

    # A: 点输入框中间（避开 @ 文字）
    if e:
        x1, y1, x2, y2 = e["bounds"]
        tap((x1 + x2) // 2 + 120, (y1 + y2) // 2)
        time.sleep(1)
        type_text(BODY)
        time.sleep(2)
        e = edit_node()
        print("A tap-center+body ->", e["text"] if e else None)

    # B: 光标移到末尾再广播
    shell("input keyevent KEYCODE_MOVE_END")
    time.sleep(0.5)
    type_text(BODY)
    time.sleep(2)
    e = edit_node()
    print("B move-end+body ->", e["text"] if e else None)

    # C: 用 ADB_INPUT_TEXT（非 base64）试一次
    shell(f"am broadcast -a ADB_INPUT_TEXT --es msg '{BODY}'")
    time.sleep(2)
    e = edit_node()
    print("C plain-broadcast ->", e["text"] if e else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
