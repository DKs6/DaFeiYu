"""Transcribe a long audio with timestamps, to locate clean full sentences.

    python scripts/asr_segments.py gsvi/ref/voice.m4a [start end]
"""
from __future__ import annotations

import sys

import torch
from transformers import WhisperForConditionalGeneration, WhisperProcessor

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MODEL = "openai/whisper-small"


def main(path: str, span: str | None) -> int:
    import librosa

    audio, _ = librosa.load(path, sr=16000, mono=True, offset=float(span.split("-")[0]) if span else 0.0,
                            duration=float(span.split("-")[1]) - float(span.split("-")[0]) if span else None)
    base = float(span.split("-")[0]) if span else 0.0
    device = "cuda" if torch.cuda.is_available() else "cpu"
    processor = WhisperProcessor.from_pretrained(MODEL)
    model = WhisperForConditionalGeneration.from_pretrained(MODEL).to(device).eval()

    chunk = 30 * 16000
    for i in range(0, len(audio), chunk):
        seg = audio[i:i + chunk]
        feats = processor(seg, sampling_rate=16000, return_tensors="pt").input_features.to(device)
        with torch.no_grad():
            ids = model.generate(feats, language="zh", task="transcribe", max_new_tokens=200)
        text = processor.batch_decode(ids, skip_special_tokens=True)[0].strip()
        print(f"[{base + i/16000:6.1f} - {base + (i+len(seg))/16000:6.1f}] {text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
