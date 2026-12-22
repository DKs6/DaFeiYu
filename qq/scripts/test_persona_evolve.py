"""Exercise persona proposal storage + apply without a live AstrBot context."""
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
    m.config = {}

    text = m.read_persona()
    print("人设长度:", len(text))
    line = next((ln for ln in text.splitlines() if ln.startswith("- 说话") or len(ln) > 30), "")
    print("拿一行当原文:", line[:50])

    pid = m.add_proposal(line, line + "（测试：这句改过）", "验证用")
    print("提案编号:", pid)
    print("待审:", [(x["id"], x["proposed"][:24]) for x in m.list_proposals()])

    ok, msg = m.apply_proposal(pid)
    print("应用:", ok, "| 新句子:", msg[:40])
    after = m.read_persona()
    print("人设是否变长:", len(after) - len(text))

    # 回滚：把人设恢复成原样
    m.write_persona(text)
    print("已回滚，人设长度:", len(m.read_persona()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
