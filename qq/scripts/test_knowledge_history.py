"""Exercise the knowledge-history helpers without a live AstrBot context."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_memory" / "main.py"


def main() -> int:
    spec = importlib.util.spec_from_file_location("mem", PLUGIN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    m = mod.Memory.__new__(mod.Memory)
    m.db_path = ROOT.parent / "self" / "memory" / "memory.db"

    rows = m.recent_knowledge(5)
    print("当前有效：", [(r["id"], r["points"][:16]) for r in rows])
    if not rows:
        return 1
    kid = rows[-1]["id"]
    new_id = m.correct_knowledge(kid, "（修订版测试）这条知识被纠正过，用来验证留痕")
    print(f"纠正 #{kid} → 新 #{new_id}")
    hist = m.knowledge_history(limit=6)
    for h in hist:
        print(f"  #{h['id']} {'有效' if h['active'] else '旧 '} {h['points'][:34]}")
    # 清理测试行
    m.drop_knowledge(new_id)
    print("已清理测试修订行")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
