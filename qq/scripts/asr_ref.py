"""Transcribe reference clips with Whisper (transformers) so GPT-SoVITS gets prompt_text.

    python scripts/asr_ref.py gsvi/ref/cand_a.wav [...]
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch
from transformers import WhisperForConditionalGeneration, WhisperProcessor

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MODEL = "openai/whisper-small"


def main(paths: list[str]) -> int:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"loading {MODEL} on {device} ...")
    processor = WhisperProcessor.from_pretrained(MODEL)
    model = WhisperForConditionalGeneration.from_pretrained(MODEL).to(device)
    model.eval()
    for p in paths:
        import librosa

        audio, _ = librosa.load(p, sr=16000, mono=True)
        feats = processor(audio, sampling_rate=16000, return_tensors="pt").input_features.to(device)
        with torch.no_grad():
            ids = model.generate(feats, language="zh", task="transcribe", max_new_tokens=200)
        text = processor.batch_decode(ids, skip_special_tokens=True)[0].strip()
        print(f"{Path(p).name}: {text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
