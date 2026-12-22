"""Verify every reference clip against ASR: prompt text must match the audio.

Mismatch makes GPT-SoVITS echo the prompt text into the output (the "味道有点像"
repetition bug), so we transcribe each clip and replace the guessed text with what
is actually said; clips that disagree strongly are marked unusable.

    python scripts/verify_lib_asr.py
"""
from __future__ import annotations

import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "gsvi" / "ref" / "lib"
MANIFEST = LIB / "manifest.json"
THRESHOLD = 0.45


def norm(text: str) -> str:
    return re.sub(r"[^\u4e00-\u9fff]", "", text)


def main() -> int:
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    import torch
    from transformers import pipeline

    device = 0 if torch.cuda.is_available() else -1
    print(f"loading whisper-small on {'cuda' if device == 0 else 'cpu'} ...")
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device=device)

    for item in items:
        wav = LIB / item["file"]
        if not wav.exists():
            item["ok"] = False
            continue
        heard = asr(str(wav), generate_kwargs={"language": "zh"}).get("text", "").strip()
        sim = SequenceMatcher(None, norm(item.get("text", "")), norm(heard)).ratio()
        item["asr_text"] = heard
        item["asr_similarity"] = round(sim, 2)
        print(f'{item["file"]:18s} sim={sim:.2f}  expected={item.get("text","")[:16]}  heard={heard[:16]}')
        if sim >= 0.8:
            item["text"] = item["text"]  # 原文本就对得上，保留（带标点更好听）
            item["ok"] = True
        elif sim >= THRESHOLD:
            item["text"] = heard        # 用实际听到的当参考文本
            item["ok"] = True
        else:
            item["ok"] = False          # 对不上，别用

    MANIFEST.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    good = [i for i in items if i.get("ok")]
    print(f"\nusable {len(good)}/{len(items)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
