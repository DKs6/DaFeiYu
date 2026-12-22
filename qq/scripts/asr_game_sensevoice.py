"""Full transcription of the clean game-voice clips with SenseVoice (fast, Chinese)."""
from __future__ import annotations

import json
import os
import re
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
JSONL = ROOT / "cache" / "game_voice_sv.jsonl"
TAG = re.compile(r"<\|[^|]+\|>")


def main() -> int:
    from funasr import AutoModel
    from modelscope import snapshot_download

    local = snapshot_download("iic/SenseVoiceSmall", cache_dir=str(MS_CACHE))
    model = AutoModel(model=local, device="cpu", disable_update=True,
                      trust_remote_code=True, hub="ms",
                      disable_pbar=True, disable_log=True)

    rows = json.loads(CLEAN.read_text(encoding="utf-8"))
    done = set()
    if JSONL.exists():
        for line in JSONL.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["file"])
            except Exception:  # noqa: BLE001
                pass
    todo = [r for r in rows if r["file"] not in done]
    print(f"共 {len(rows)} 条，已转 {len(done)}，待转 {len(todo)}", flush=True)

    t0 = time.time()
    with JSONL.open("a", encoding="utf-8") as fh:
        for i, r in enumerate(todo, 1):
            path = PCM / r["file"]
            if not path.exists():
                continue
            try:
                res = model.generate(input=str(path), cache={}, language="zh",
                                     use_itn=True, batch_size_s=60)
                raw = res[0]["text"] if res else ""
            except Exception as exc:  # noqa: BLE001
                print(f"  {r['file']} 失败: {exc}", flush=True)
                continue
            tags = TAG.findall(raw)
            emo = next((t.strip("<|>") for t in tags if t.strip("<|>").isupper()), "")
            text = TAG.sub("", raw).strip()
            fh.write(json.dumps({**r, "asr": text, "emotion": emo}, ensure_ascii=False) + "\n")
            fh.flush()
            if i % 40 == 0:
                print(f"  {i}/{len(todo)}  {time.time()-t0:.0f}s  {text[:24]}", flush=True)
    print(f"完成，用时 {time.time()-t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
