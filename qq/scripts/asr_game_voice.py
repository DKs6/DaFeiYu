"""Transcribe the clean game-voice clips (resumable, writes JSONL as it goes)."""
from __future__ import annotations

import json
import os
import sys
import wave
from pathlib import Path

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
os.environ.setdefault("NO_PROXY", "*")

PCM = ROOT / "cache" / "game_voice_pcm"
CLEAN = ROOT / "cache" / "game_voice_clean.json"
JSONL = ROOT / "cache" / "game_voice_asr.jsonl"


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, sr


def main() -> int:
    from transformers import pipeline

    rows = json.loads(CLEAN.read_text(encoding="utf-8"))
    done = set()
    if JSONL.exists():
        for line in JSONL.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["file"])
            except Exception:  # noqa: BLE001
                pass
    todo = [r for r in rows if r["file"] not in done]
    print(f"共 {len(rows)} 条，已转 {len(done)}，待转 {len(todo)}")

    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device=-1)
    with JSONL.open("a", encoding="utf-8") as fh:
        for i, r in enumerate(todo, 1):
            path = PCM / r["file"]
            if not path.exists():
                continue
            try:
                audio, sr = read_wav(path)
                tr = asr({"raw": audio, "sampling_rate": sr},
                         generate_kwargs={"language": "zh", "num_beams": 1})
                text = (tr.get("text") or "").strip()
            except Exception as exc:  # noqa: BLE001
                print(f"  {r['file']} 失败: {exc}")
                continue
            fh.write(json.dumps({**r, "asr": text}, ensure_ascii=False) + "\n")
            fh.flush()
            if i % 25 == 0:
                print(f"  {i}/{len(todo)} …{text[:24]}")
    print("完成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
