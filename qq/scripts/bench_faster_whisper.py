"""Benchmark faster-whisper on a slice of the 弗洛洛 collection (speed + quality)."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("NO_PROXY", "*")

WAV = ROOT / "cache" / "fururu" / "BV1Js8Tz5EyX.wav"


def main() -> int:
    from faster_whisper import WhisperModel

    t0 = time.time()
    model = WhisperModel("small", device="cpu", compute_type="int8",
                         download_root=str(ROOT / ".cache" / "fw"))
    print(f"模型加载 {time.time()-t0:.1f}s")

    t0 = time.time()
    segments, info = model.transcribe(str(WAV), language="zh", beam_size=1,
                                      vad_filter=True, initial_prompt="以下是鸣潮角色弗洛洛的语音台词。")
    out = []
    for s in segments:
        out.append((s.start, s.end, s.text.strip()))
        if len(out) >= 12:
            break
    print(f"前 12 段耗时 {time.time()-t0:.1f}s | 语言 {info.language}")
    for st, en, tx in out:
        print(f"  [{st:6.1f}-{en:6.1f}] {tx[:50]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
