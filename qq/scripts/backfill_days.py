"""把已有的日记灌进 memory.db 的 days 表（一天一条的长期档案）。

    python qq/scripts/backfill_days.py            # 按 self/notes/diary/*.md 回填
    python qq/scripts/backfill_days.py --dry      # 只打印，不写库

原始 events 只有 120 天（以前是 4000 条），days 永久保留；
已经有了的日期会被覆盖（日记改过就跟着更新）。
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]          # DaFeiYu/
DB = ROOT / "self" / "memory" / "memory.db"
DIARY_DIR = ROOT / "self" / "notes" / "diary"


def day_range(day: str) -> tuple[float, float]:
    start = datetime.strptime(day, "%Y-%m-%d")
    return start.timestamp(), (start + timedelta(days=1)).timestamp()


def read_diary(path: Path) -> str:
    """日记文件 → 一段干净的正文（去掉标题行和多余空行）。"""
    body = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        body.append(line)
    return re.sub(r"\n{2,}", "\n", "\n".join(body)).strip()


def stats_of(conn: sqlite3.Connection, day: str) -> dict:
    start, end = day_range(day)
    row = conn.execute(
        "SELECT SUM(text LIKE '看了%'), SUM(text LIKE '%留了评论%'),"
        " SUM(kind='chat'), SUM(kind='self') FROM events WHERE ts >= ? AND ts < ?",
        (start, end),
    ).fetchone()
    videos, comments, chat, self_n = (int(x or 0) for x in (row or (0, 0, 0, 0)))
    return {"videos": videos, "comments": comments, "chat": chat, "self": self_n}


def main(argv: list[str]) -> int:
    dry = "--dry" in argv
    if not DB.exists():
        print(f"没找到 {DB}")
        return 1
    files = sorted(DIARY_DIR.glob("*.md"))
    if not files:
        print(f"{DIARY_DIR} 下没有日记")
        return 1

    written = 0
    with sqlite3.connect(DB, timeout=10) as conn:
        if not dry:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS days (day TEXT PRIMARY KEY,"
                " text TEXT NOT NULL, stats TEXT NOT NULL DEFAULT '{}', ts REAL NOT NULL)")
        print(f"{'日期':12s} {'字数':>4s} {'视频':>4s} {'评论':>4s} {'聊天':>4s}")
        for path in files:
            day = path.stem
            try:
                datetime.strptime(day, "%Y-%m-%d")
            except ValueError:
                continue
            text = read_diary(path)
            if not text:
                continue
            stats = stats_of(conn, day)
            print(f"{day:12s} {len(text):4d} {stats['videos']:4d} "
                  f"{stats['comments']:4d} {stats['chat']:4d}")
            if dry:
                continue
            conn.execute(
                "INSERT INTO days(day, text, stats, ts) VALUES (?,?,?,?)"
                " ON CONFLICT(day) DO UPDATE SET text=excluded.text,"
                " stats=excluded.stats, ts=excluded.ts",
                (day, text[:600], json.dumps(stats, ensure_ascii=False), time.time()))
            written += 1
        if not dry:
            conn.commit()
    print(f"\n{'（dry run，未写入）' if dry else f'写入 {written} 条 day 记录'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
