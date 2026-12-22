"""Transcribe the new candidate refs (whisper-small, local cache) and synth samples."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("NO_PROXY", "*")

import requests  # noqa: E402

CAND = ROOT / "docs" / "voice-ref-candidates"
OUT = ROOT / "docs" / "voice-audition" / "newrefs"
GSVI = "http://127.0.0.1:9880/tts"
TEXT = "这句话是用新找的参考音频合成的，你听听像不像弗洛洛"


def main() -> int:
    import soundfile as sf
    from transformers import pipeline

    asr = pipeline("automatic-speech-recognition",
                   model="openai/whisper-small",
                   device="cuda" if os.environ.get("USE_CUDA") else -1)
    manifest = json.loads((CAND / "manifest.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    for i, m in enumerate(manifest, 1):
        ref = CAND / m["file"]
        audio, sr = sf.read(str(ref))
        try:
            tr = asr({"raw": audio, "sampling_rate": sr}, generate_kwargs={"language": "zh"})
            text = (tr.get("text") or "").strip()
        except Exception as exc:  # noqa: BLE001
            print(f"#{i} 转写失败: {exc}")
            continue
        print(f"#{i} {ref.name}: {text!r}")
        m["prompt_text"] = text
        payload = {
            "text": TEXT, "text_lang": "zh",
            "ref_audio_path": str(ref), "prompt_text": text, "prompt_lang": "zh",
            "text_split_method": "cut5", "batch_size": 1, "media_type": "wav",
            "streaming_mode": False, "speed_factor": 1.0, "temperature": 0.9,
            "top_k": 10, "top_p": 0.9,
        }
        try:
            r = requests.post(GSVI, json=payload, timeout=240)
        except Exception as exc:  # noqa: BLE001
            print("  合成失败:", exc)
            continue
        if r.status_code != 200:
            print("  HTTP", r.status_code, r.text[:140])
            continue
        out = OUT / f"synth_ref{i:02d}.wav"
        out.write_bytes(r.content)
        print(f"  → {out.name} ({len(r.content)/1024:.0f}KB)")
    (CAND / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
