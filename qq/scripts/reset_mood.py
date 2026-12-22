"""把心情状态重置到基线（测试后清理用）。"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = Path(__file__).resolve().parent.parent.parent / "self" / "memory" / "memory.db"


def main() -> int:
    con = sqlite3.connect(DB)
    con.execute("UPDATE mood_state SET value=70, updated=0, last_reason='', "
                "last_delta=0, last_change=0, last_hint=0")
    con.execute("DELETE FROM mood_emotion")
    con.execute("DELETE FROM mood_log")
    con.commit()
    con.close()
    print("心情已重置到基线 70")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
