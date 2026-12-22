"""Compare whisper-small vs whisper-medium on one 弗洛洛 clip (downloads medium on first run)."""
from __future__ import annotations

import json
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

CAND = ROOT / "docs" / "voice-ref-candidates2"


def main() -> int:
    import soundfile as sf
    from transformers import pipeline

    files = sorted(CAND.glob("ref_*.wav"))[:2]
    for name in ("openai/whisper-small", "openai/whisper-medium"):
        t0 = time.time()
        try:
            asr = pipeline("automatic-speech-recognition", model=name, device=-1)
        except Exception as exc:  # noqa: BLE001
            print(f"{name}: 加载失败 {str(exc)[:120]}")
            continue
        print(f"{name}: 加载 {time.time()-t0:.0f}s")
        for f in files:
            audio, sr = sf.read(str(f))
            t1 = time.time()
            tr = asr({"raw": audio, "sampling_rate": sr}, generate_kwargs={"language": "zh"})
            print(f"  {f.name}: {(tr.get('text') or '').strip()[:60]!r} ({time.time()-t1:.0f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
