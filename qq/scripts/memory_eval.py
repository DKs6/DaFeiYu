# -*- coding: utf-8 -*-
r"""大肥鱼记忆召回评估（只读，跑在 memory.db 的副本上）。

用法（一定要用 AstrBot 的 venv，插件依赖 astrbot.api）：
    qq\astrbot\.venv\Scripts\python.exe qq\scripts\memory_eval.py
    ... memory_eval.py --db self/memory/memory.db --eval self/memory/eval.jsonl
    ... memory_eval.py --strict        # recall@3 < 0.85 或负例通过率 < 0.9 时退出码 1

eval.jsonl 一行一条：
    {"query":"我的B站号叫什么","expect_ids":[24]}
    {"query":"火羽是谁","expect_ids":[25,1241,1317]}
    {"query":"Java课讲什么","expect_ids":[],"negative":true}
也支持 expect_any（文本包含任意一个就算命中），适合不想绑 id 的问法。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # DaFeiYu/
DEFAULT_DB = ROOT / "self" / "memory" / "memory.db"
DEFAULT_EVAL = ROOT / "self" / "memory" / "eval.jsonl"
PLUGIN = ROOT / "qq" / "astrbot" / "data" / "plugins" / "dafeiyu_memory" / "main.py"
ASTRBOT = ROOT / "qq" / "astrbot"


def load_memory(db_path: Path):
    sys.path.insert(0, str(ASTRBOT))
    spec = importlib.util.spec_from_file_location("dafeiyu_memory_eval", PLUGIN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    m = object.__new__(mod.Memory)
    m.db_path = db_path
    m.config = {"owner_id": "2868452967"}
    m._init_db()
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--eval", default=str(DEFAULT_EVAL))
    ap.add_argument("--topk", type=int, default=5)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()

    src = Path(args.db)
    eval_path = Path(args.eval)
    if not src.exists():
        print(f"找不到记忆库：{src}")
        return 2
    if not eval_path.exists():
        print(f"找不到评估集：{eval_path}")
        return 2

    # 跑副本，避免评估本身改到 last_recall_ts
    tmpdir = ROOT / "backups" / "p0-eval"
    tmpdir.mkdir(parents=True, exist_ok=True)
    db = tmpdir / "memory.db"
    if db.exists():
        db.unlink()
    with sqlite3.connect(src) as s, sqlite3.connect(db) as d:
        s.backup(d)
    m = load_memory(db)

    rows = []
    for line in eval_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            rows.append(json.loads(line))
        except Exception as exc:  # noqa: BLE001
            print(f"[skip] 坏行：{exc}")
    if not rows:
        print("评估集是空的。")
        return 2

    hit1 = hit3 = hit5 = mrr = 0.0
    pos = neg = neg_ok = 0
    misses = []
    for row in rows:
        q = str(row.get("query") or "").strip()
        if not q:
            continue
        expect_ids = [int(x) for x in (row.get("expect_ids") or [])]
        expect_any = [str(x) for x in (row.get("expect_any") or [])]
        negative = bool(row.get("negative"))
        hits = m.search_facts(q, "owner", max(args.topk, 5))
        ids = [h["id"] for h in hits]
        texts = [h["text"] for h in hits]

        def matched(item_id: int, text: str) -> bool:
            if item_id in expect_ids:
                return True
            return any(w and w in text for w in expect_any)

        rank = next((i + 1 for i, (iid, t) in enumerate(zip(ids, texts))
                     if matched(iid, t)), None)
        if negative:
            neg += 1
            ok = not hits
            neg_ok += ok
            if not ok:
                misses.append((q, "负例误召回", [(i, t[:30]) for i, t in zip(ids, texts)]))
            continue
        if not expect_ids and not expect_any:
            continue
        pos += 1
        if rank:
            mrr += 1.0 / rank
            hit1 += rank <= 1
            hit3 += rank <= 3
            hit5 += rank <= 5
        else:
            misses.append((q, "未命中", [(i, t[:30]) for i, t in zip(ids, texts)]))

    print(f"评估集：{eval_path}")
    print(f"正例 {pos} 条，负例 {neg} 条，top-{args.topk}")
    if pos:
        print(f"recall@1 {hit1 / pos:.1%}  recall@3 {hit3 / pos:.1%}"
              f"  recall@5 {hit5 / pos:.1%}  MRR {mrr / pos:.3f}")
    if neg:
        print(f"负例通过率 {neg_ok / neg:.1%}")
    if misses:
        print("\n没过的：")
        for q, why, got in misses:
            print(f"- {q}（{why}）")
            for i, t in got[:3]:
                print(f"    #{i} {t}")
    ok = True
    if pos and hit3 / pos < 0.85:
        ok = False
    if neg and neg_ok / neg < 0.9:
        ok = False
    if args.strict and not ok:
        print("\n未达标：recall@3 ≥ 85%，负例通过率 ≥ 90%")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
