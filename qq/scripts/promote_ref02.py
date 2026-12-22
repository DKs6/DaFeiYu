"""Promote the user-approved clean ref (manual_ref02) into several emotion buckets."""
from __future__ import annotations

import importlib.util
import json
import random
import sys
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "gsvi" / "ref" / "lib"
MANIFEST = LIB / "manifest.json"
LINE = "来吧，让我们一起，完成这场万众期待的演奏。"
BUCKETS = ("calm", "warm", "serious", "bright")


def main() -> int:
    rows = json.loads(MANIFEST.read_text(encoding="utf-8"))
    base = {"file": "manual_ref02.wav", "text": LINE, "expected": LINE,
            "start": 386.0, "duration": 3.45, "source": "BV1Js8Tz5EyX"}
    added = 0
    have = Counter(r.get("emotion") for r in rows if r.get("file") == base["file"])
    for emo in BUCKETS:
        if have[emo] == 0:
            rows.append({**base, "emotion": emo})
            added += 1
    MANIFEST.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"参考库 {len(rows)} 条（manual_ref02 新增 {added} 个情绪桶）")

    spec = importlib.util.spec_from_file_location(
        "v", ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_voice" / "main.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    hit = 0
    for _ in range(40):
        ref, _, _, _ = mod.pick_ref(random.choice(BUCKETS))
        hit += ref.name == "manual_ref02.wav"
    print(f"抽样 40 次，用到新参考 {hit} 次（约 {hit/40:.0%}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
