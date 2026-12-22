"""Download SenseVoiceSmall into the workspace and transcribe a few clips."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
MS_CACHE = ROOT / ".cache" / "ms"
MS_CACHE.mkdir(parents=True, exist_ok=True)
os.environ["MODELSCOPE_CACHE"] = str(MS_CACHE)
os.environ["MODELSCOPE_HOME"] = str(MS_CACHE)
os.environ["NO_PROXY"] = "*"

PCM = ROOT / "cache" / "game_voice_pcm"
CLEAN = ROOT / "cache" / "game_voice_clean.json"


def main() -> int:
    from modelscope import snapshot_download

    t0 = time.time()
    local = snapshot_download("iic/SenseVoiceSmall", cache_dir=str(MS_CACHE))
    print(f"下载/定位模型 {time.time()-t0:.1f}s → {local}")

    from funasr import AutoModel

    t0 = time.time()
    model = AutoModel(model=local, device="cpu", disable_update=True,
                      trust_remote_code=True, hub="ms")
    print(f"模型加载 {time.time()-t0:.1f}s")

    rows = json.loads(CLEAN.read_text(encoding="utf-8"))[:6]
    t0 = time.time()
    for r in rows:
        res = model.generate(input=str(PCM / r["file"]), cache={}, language="zh",
                             use_itn=True, batch_size_s=60)
        text = res[0]["text"] if res else ""
        print(f"  {r['file']} {r['secs']}s\n    {text!r}")
    print(f"{len(rows)} 条 {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
