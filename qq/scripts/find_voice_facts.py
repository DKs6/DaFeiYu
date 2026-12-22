"""Find voice-related facts in memory (edge / tts / 语音)."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DB = Path(__file__).resolve().parent.parent.parent / "self" / "memory" / "memory.db"


def main() -> int:
    con = sqlite3.connect(DB, timeout=10)
    q = "SELECT id, kind, text FROM facts WHERE text LIKE ? OR text LIKE ? OR text LIKE ?"
    rows = con.execute(q, ("%edge%", "%tts%", "%语音%")).fetchall()
    print(f"相关记忆 {len(rows)} 条：")
    for kid, kind, text in rows[:15]:
        print(f"  #{kid} [{kind}] {text[:70]}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
