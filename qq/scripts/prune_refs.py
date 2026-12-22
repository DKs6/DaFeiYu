"""参考库降权：移除带 BGM 的旧参考，并把干净参考补齐到每个情绪桶。

    python scripts/prune_refs.py --dry-run
    python scripts/prune_refs.py
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "gsvi" / "ref" / "lib"
MANIFEST = LIB / "manifest.json"
CLEAN_PREFIX = ("sub_", "sb_", "rd_", "radio_", "manual")
MIN_PER_BUCKET = 3

COLD_HINTS = ("不必", "无需", "随你", "罢了", "呵", "无聊", "无所谓", "不必在意")
SERIOUS_HINTS = ("现在", "必须", "记住", "决定", "代价", "代价", "结束", "最后")
BRIGHT_HINTS = ("！", "好", "真", "有趣", "喜欢", "开心")
QUESTION_HINTS = ("？", "吗", "呢", "什么", "为什么", "难道")


def is_clean(name: str) -> bool:
    return name.startswith(CLEAN_PREFIX)


def guess(text: str) -> str | None:
    t = text or ""
    if any(h in t for h in COLD_HINTS):
        return "cold"
    if t.endswith("？") or any(h in t for h in QUESTION_HINTS):
        return "question"
    if "！" in t or any(h in t for h in BRIGHT_HINTS):
        return "bright"
    if any(h in t for h in SERIOUS_HINTS):
        return "serious"
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = json.loads(MANIFEST.read_text(encoding="utf-8"))
    print(f"原参考 {len(rows)} 条")

    kept = [r for r in rows if is_clean(r["file"])]
    dropped = [r for r in rows if not is_clean(r["file"])]
    print(f"移除旧参考 {len(dropped)} 条：" + "、".join(r["file"] for r in dropped))
    print(f"保留干净参考 {len(kept)} 条")

    counts = Counter(r.get("emotion") or "calm" for r in kept)
    print("移除后分布:", dict(counts))

    # 把 calm 里能判定出情绪的，挪到对应桶，直到每个桶够 MIN_PER_BUCKET
    random.seed(0)
    calm_pool = [r for r in kept if (r.get("emotion") or "calm") == "calm"]
    random.shuffle(calm_pool)
    for bucket in ("cold", "serious", "bright", "question"):
        need = MIN_PER_BUCKET - counts.get(bucket, 0)
        if need <= 0:
            continue
        for r in list(calm_pool):
            if need <= 0:
                break
            if guess(r.get("text", "")) == bucket:
                r["emotion"] = bucket
                calm_pool.remove(r)
                counts[bucket] += 1
                counts["calm"] -= 1
                need -= 1
        # 判定不出来就硬挪（宁可桶里有东西，也不要空）
        while need > 0 and calm_pool:
            r = calm_pool.pop()
            r["emotion"] = bucket
            counts[bucket] += 1
            counts["calm"] -= 1
            need -= 1

    final = Counter(r.get("emotion") or "calm" for r in kept)
    print("调整后分布:", dict(final))

    if args.dry_run:
        print("（dry-run，未写入）")
        return 0

    backup = LIB / f"manifest_backup_{time.strftime('%Y%m%d_%H%M%S')}.json"
    shutil.copy2(MANIFEST, backup)
    MANIFEST.write_text(json.dumps(kept, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已写入 {MANIFEST.name}（备份 {backup.name}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
