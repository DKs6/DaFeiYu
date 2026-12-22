"""Trim stored chat history so a single session can't grow to megabytes.

AstrBot replays the stored conversation on every request; one QQ session had
reached 2.9 MB, which bloated the process (2 GB RAM) and made the provider
reject the body ("length limit exceeded").

    python scripts/trim_conversations.py            # 只统计
    python scripts/trim_conversations.py --apply     # 真裁剪
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "data_v4.db"
KEEP_MESSAGES = 60          # 每条会话最多保留多少条消息
MAX_CHARS = 200_000         # 以及字符上限


def trim_content(content: str) -> str:
    try:
        msgs = json.loads(content)
    except Exception:  # noqa: BLE001
        return content if len(content) <= MAX_CHARS else "[]"
    if not isinstance(msgs, list):
        return content
    msgs = msgs[-KEEP_MESSAGES:]
    text = json.dumps(msgs, ensure_ascii=False)
    while len(text) > MAX_CHARS and len(msgs) > 6:
        msgs = msgs[1:]
        text = json.dumps(msgs, ensure_ascii=False)
    return text


def main(apply: bool = False) -> int:
    con = sqlite3.connect(DB, timeout=20)
    rows = con.execute("SELECT inner_conversation_id, conversation_id, length(content) FROM conversations").fetchall()
    for cid, conv, size in rows:
        print(f"{conv[:36]:38s} {size/1_000_000:8.2f} MB")
    if not apply:
        print("\n(dry-run，加 --apply 才真的裁)")
        return 0

    backup = DB.with_suffix(f".backup-{int(time.time())}.db")
    shutil.copy2(DB, backup)
    print(f"\n备份: {backup}")

    changed = 0
    for cid, conv, size in rows:
        content = con.execute(
            "SELECT content FROM conversations WHERE inner_conversation_id=?", (cid,)
        ).fetchone()[0]
        new = trim_content(content)
        if new != content:
            con.execute(
                "UPDATE conversations SET content=?, token_usage=0, updated_at=? WHERE inner_conversation_id=?",
                (new, time.strftime("%Y-%m-%d %H:%M:%S"), cid),
            )
            changed += 1
            print(f"  裁剪 {conv[:30]}: {len(content)/1_000_000:.2f} MB -> {len(new)/1_000_000:.2f} MB")
    con.commit()
    con.close()
    print(f"\n完成，改动 {changed} 条会话")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--apply" in sys.argv))
