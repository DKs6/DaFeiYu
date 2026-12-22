"""Inspect (and optionally flush) the pending-draft table."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT.parent / "self" / "memory" / "memory.db"


def main(flush: bool = False) -> int:
    con = sqlite3.connect(DB, timeout=10)
    try:
        rows = con.execute("SELECT id, kind, payload, text, status FROM pending ORDER BY id").fetchall()
    except sqlite3.OperationalError as exc:
        print("no pending table:", exc)
        return 1
    print(f"{len(rows)} 条草稿")
    for pid, kind, payload, text, status in rows:
        print(f"  #{pid} [{status}] {kind} {payload[:80]} -> {text[:40]}")
    con.close()
    if flush:
        print("flush 只是查看，不会发送")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--flush" in sys.argv))
