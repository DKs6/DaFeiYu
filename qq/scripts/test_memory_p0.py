r"""P0 记忆自测：同键去重、软删除/恢复、召回命中（跑在 memory.db 副本上）。

用法：
    qq\astrbot\.venv\Scripts\python.exe qq\scripts\test_memory_p0.py
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DAFEIYU = Path(__file__).resolve().parent.parent.parent
DB = DAFEIYU / "self" / "memory" / "memory.db"
COPY = DAFEIYU / "backups" / "p0-selftest" / "memory.db"
COPY.parent.mkdir(parents=True, exist_ok=True)
with sqlite3.connect(DB) as src, sqlite3.connect(COPY) as dst:
    src.backup(dst)

sys.path.insert(0, str(DAFEIYU / "qq" / "astrbot"))
spec = importlib.util.spec_from_file_location(
    "mem_selftest", DAFEIYU / "qq" / "astrbot" / "data" / "plugins" / "dafeiyu_memory" / "main.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

m = object.__new__(mod.Memory)
m.db_path = COPY
m.config = {"owner_id": "2868452967"}
m._init_db()


def main() -> int:
    # 1) 同键只留最新
    m.add_fact("测试P0身高 170", "chat", "测试.身高", 0.8, 0.9, "test")
    m.add_fact("测试P0身高 175", "chat", "测试.身高", 0.8, 0.9, "test")
    with sqlite3.connect(COPY) as c:
        rows = c.execute(
            "SELECT text, active FROM facts WHERE fact_key='测试.身高' ORDER BY id").fetchall()
    ok_key = len(rows) == 2 and rows[0][1] == 0 and rows[1][1] == 1
    print("同键去重:", "✅" if ok_key else "❌", rows)

    # 2) 软删除 / 回收站 / 恢复
    with sqlite3.connect(COPY) as c:
        fid = c.execute("SELECT id FROM facts WHERE text='测试P0身高 175'").fetchone()[0]
    ok_del = m.forget_fact(fid)
    trash = m.trash_facts("owner", 5)
    ok_restore = m.restore_fact(fid)
    print("软删除/恢复:", "✅" if (ok_del and ok_restore and any(t["id"] == fid for t in trash)) else "❌")

    # 3) 召回：相关的事实要能被检索到
    got = m.recall_facts("测试P0身高多少", 8, 600, "owner")
    print("召回:", "✅" if "测试P0身高 175" in got else "❌", got[:3])

    # 4) 空查询不注入随机事实（旧实现会按新鲜度塞满）
    print("空查询:", "✅" if m.recall_facts("", 8) == [] else "❌", m.recall_facts("", 8)[:2])

    with sqlite3.connect(COPY) as c:
        c.execute("DELETE FROM facts WHERE text LIKE '测试P0%'")
    print("测试数据已清理；库副本：", COPY)
    return 0 if (ok_key and ok_del and ok_restore) else 1


if __name__ == "__main__":
    raise SystemExit(main())
