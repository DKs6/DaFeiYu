"""Check keyword retrieval on the knowledge table."""
from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = Path(__file__).resolve().parent.parent.parent / "self" / "memory" / "memory.db"


def search(query: str, limit: int = 3) -> list[tuple]:
    words = [w for w in re.findall(r"[\u4e00-\u9fa5]{2,6}|[A-Za-z]{3,}", query or "")][:6]
    if not words:
        return []
    where = " OR ".join(["topic LIKE ? OR points LIKE ? OR title LIKE ?"] * len(words))
    params: list[str] = []
    for w in words:
        params += [f"%{w}%"] * 3
    con = sqlite3.connect(DB)
    rows = con.execute(
        f"SELECT topic, points FROM knowledge WHERE {where} ORDER BY id DESC LIMIT ?",
        (*params, limit)).fetchall()
    con.close()
    return rows


def main() -> int:
    for q in ("怎么省 token", "六路看懂是什么", "今天天气不错"):
        print(f"「{q}」→", search(q)[:2] or "（没匹配）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
