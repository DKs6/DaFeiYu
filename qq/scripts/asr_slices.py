"""Transcribe the training slices incrementally (stdlib wav reader, resumable)."""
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

SLICES = ROOT / "cache" / "ft_slices"
JSONL = SLICES / "asr.jsonl"


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, sr


def main() -> int:
    from transformers import pipeline

    manifest = json.loads((SLICES / "manifest.json").read_text(encoding="utf-8"))
    done = set()
    if JSONL.exists():
        for line in JSONL.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["file"])
            except Exception:  # noqa: BLE001
                pass
    todo = [m for m in manifest if m["file"] not in done]
    print(f"共 {len(manifest)} 段，已转 {len(done)}，待转 {len(todo)}")

    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device=-1)
    with JSONL.open("a", encoding="utf-8") as fh:
        for i, m in enumerate(todo, 1):
            path = SLICES / m["file"]
            try:
                audio, sr = read_wav(path)
                tr = asr({"raw": audio, "sampling_rate": sr},
                         generate_kwargs={"language": "zh"})
                text = (tr.get("text") or "").strip()
            except Exception as exc:  # noqa: BLE001
                print(f"  {m['file']} 失败: {exc}")
                continue
            fh.write(json.dumps({**m, "asr": text}, ensure_ascii=False) + "\n")
            fh.flush()
            print(f"  [{i}/{len(todo)}] {m['file']} {text[:30]}")
    print("完成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
