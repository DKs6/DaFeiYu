"""Reproduce the "@ + body" comment flow step by step, dumping the input box each time."""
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
    return "<no EditText>"


def step(label: str) -> None:
    print(f"{label:28s} | EditText = {edit_text()!r}")


def main() -> int:
    bili_ui.open_video("BV1UEnJ6WEs9")
    time.sleep(2)
    print("open_comments:", bili_ui.open_comments())
    time.sleep(2)

    nodes = bili_ui.dump_nodes()
    box = None
    for hint in ("喵两句", "说点什么", "发条评论", "说两句", "友善", "评论区"):
        box = bili_ui.find(nodes, text=hint, contains=True)
        if box:
            break
    if not box:
        box = bili_ui.find(nodes, cls="EditText")
    if not box:
        for n in nodes:
            x1, y1, x2, y2 = n["bounds"]
            if y1 > 1740 and y2 <= 1920 and n["text"].strip() and (y2 - y1) < 140:
                box = n
                break
    print("input bar:", box["bounds"] if box else None)
    if not box:
        return 1
    tap(*box["center"])
    time.sleep(2)
    step("1. tap input")

    tap(400, 1790)  # @ 图标
    time.sleep(2)
    step("2. tap @ icon")

    type_text(MENTION)
    time.sleep(2.5)
    step("3. type name")

    cand = (bili_ui.find(bili_ui.dump_nodes(), desc="提及用户候选", contains=True)
            or bili_ui.find(bili_ui.dump_nodes(), text=MENTION))
    print("candidate:", cand["bounds"] if cand else None)
    if cand:
        tap(*cand["center"])
        time.sleep(2)
        step("4. tap candidate")

    # 方案 A：直接广播正文（当前实现）
    type_text(BODY)
    time.sleep(2)
    step("5a. broadcast body")

    # 方案 B：先点输入框再广播
    nodes = bili_ui.dump_nodes()
    edit = bili_ui.find(nodes, cls="EditText")
    if edit:
        tap(*edit["center"])
        time.sleep(1)
        type_text(BODY)
        time.sleep(2)
        step("5b. refocus + body")

    print("\nnow on screen:", [n["text"][:30] for n in bili_ui.dump_nodes() if n["text"]][:8])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
