"""Re-transcribe the reference library clips with a bigger Whisper model.

The small model mangles Chinese names/poetry; the prompt_text must match the audio
closely or zero-shot cloning degrades.

    python scripts/retranscribe_lib.py [model]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "gsvi" / "ref" / "lib"
MANIFEST = LIB / "manifest.json"


def main(model_name: str = "openai/whisper-medium") -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    import torch
    from transformers import pipeline

    device = 0 if torch.cuda.is_available() else -1
    print(f"loading {model_name} on {'cuda' if device == 0 else 'cpu'} ...")
    asr = pipeline("automatic-speech-recognition", model=model_name, device=device)

    for item in manifest:
        wav = str(LIB / item["file"])
        out = asr(wav, generate_kwargs={"language": "zh"})
        text = (out.get("text") or "").strip()
        print(f'{item["file"]:18s} {item["text"][:20]}  ->  {text[:30]}')
        if text:
            item["text_medium"] = text
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("updated", MANIFEST)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "openai/whisper-medium"))
