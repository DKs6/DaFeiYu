# -*- coding: utf-8 -*-
r"""把 memory.db 迁移到 v2/v3（补列/索引/建表/回填，不动已有事实）。

一般不需要手动跑：AstrBot 下次启动时 dafeiyu_memory 会自己迁移。
停机前想先迁好、或者启动时怕抢锁，可以手动跑一次：
    qq\astrbot\.venv\Scripts\python.exe qq\scripts\migrate_memory_v2.py
"""
from __future__ import annotations

import argparse
import importlib.util
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "qq" / "astrbot" / "data" / "plugins" / "dafeiyu_memory" / "main.py"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "self" / "memory" / "memory.db"))
    args = ap.parse_args()
    db = Path(args.db)
    if not db.exists():
        print(f"找不到记忆库：{db}")
        return 2

    sys.path.insert(0, str(ROOT / "qq" / "astrbot"))
    spec = importlib.util.spec_from_file_location("dafeiyu_memory_migrate", PLUGIN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    with sqlite3.connect(db) as c:
        before = c.execute("PRAGMA user_version").fetchone()[0]
        n_before = c.execute("SELECT COUNT(*) FROM facts").fetchone()[0]

    m = object.__new__(mod.Memory)
    m.db_path = db
    m.config = {}
    m._init_db()

    with sqlite3.connect(db) as c:
        after = c.execute("PRAGMA user_version").fetchone()[0]
        n_after = c.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        cols = [r[1] for r in c.execute("PRAGMA table_info(facts)")]
        ecols = [r[1] for r in c.execute("PRAGMA table_info(events)")]
        imp = c.execute(
            "SELECT ROUND(importance,2), COUNT(*) FROM facts GROUP BY 1 ORDER BY 2 DESC").fetchall()
        entities = c.execute("SELECT COUNT(*) FROM entities").fetchone()[0]
        links = c.execute("SELECT COUNT(*) FROM fact_entities").fetchone()[0]
        narratives = c.execute("SELECT COUNT(*) FROM narratives").fetchone()[0]
        vectors = c.execute("SELECT COUNT(*) FROM fact_vectors").fetchone()[0]
    print(f"user_version {before} → {after}")
    print(f"facts {n_before} → {n_after}")
    print("facts 新列:", ", ".join(cols))
    print("events 新列:", ", ".join(ecols))
    print("importance 分布:", imp)
    print(f"entities {entities}，fact_entities {links}，narratives {narratives}，"
          f"fact_vectors {vectors}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
