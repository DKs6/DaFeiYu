"""Benchmark FunASR (SenseVoiceSmall) on a few 弗洛洛 clips before running the whole set."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("MODELSCOPE_CACHE", str(ROOT / ".cache" / "ms"))
os.environ.setdefault("NO_PROXY", "*")

PCM = ROOT / "cache" / "game_voice_pcm"
CLEAN = ROOT / "cache" / "game_voice_clean.json"


def main() -> int:
    from funasr import AutoModel

    rows = json.loads(CLEAN.read_text(encoding="utf-8"))
    sample = rows[:6]
    t0 = time.time()
    model = AutoModel(
        model="SenseVoiceSmall",
        device="cpu",
        disable_update=True,
        trust_remote_code=True,
    )
    print(f"模型加载 {time.time()-t0:.1f}s")

    t0 = time.time()
    for r in sample:
        path = PCM / r["file"]
        res = model.generate(input=str(path), cache={}, language="zh",
                             use_itn=True, batch_size_s=60,
                             merge_vad=True, merge_length_s=15)
        text = res[0]["text"] if res else ""
        print(f"  {r['file']} {r['secs']}s\n    {text!r}")
    print(f"{len(sample)} 条耗时 {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
