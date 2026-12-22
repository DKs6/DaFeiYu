"""Send the waiting drafts through the API (used once to flush the backlog)."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402

DB = QQ_ROOT.parent / "self" / "memory" / "memory.db"
SKIP = {1}  # 这条已经手动回过，别重复


def main() -> int:
    con = sqlite3.connect(DB, timeout=10)
    rows = con.execute("SELECT id, payload, text FROM pending WHERE status='wait' ORDER BY id").fetchall()
    for pid, payload, text in rows:
        p = json.loads(payload)
        if pid in SKIP:
            con.execute("UPDATE pending SET status='rejected' WHERE id=?", (pid,))
            con.commit()
            print(f"#{pid} 跳过（已手动回过）")
            continue
        r = bili_api.comment(p["bvid"], text, int(p.get("root") or 0) or None,
                             int(p.get("parent") or 0) or None)
        ok = r.get("code") == 0
        if ok:
            con.execute("UPDATE pending SET status='sent' WHERE id=?", (pid,))
            con.commit()
        print(f"#{pid} -> {p.get('user')}: code={r.get('code')} {'已发' if ok else '失败'}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
