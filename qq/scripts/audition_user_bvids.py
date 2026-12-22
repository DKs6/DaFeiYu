"""Transcribe the user-supplied candidates, synth one sample per ref, build an audition pack."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("NO_PROXY", "*")

CAND = ROOT / "docs" / "voice-ref-candidates2"
OUT = ROOT / "docs" / "voice-audition" / "user_bvids"
GSVI = "http://127.0.0.1:9880/tts"
TEXT = "这句是用你找的参考合成的，你听听像不像弗洛洛"
PICK = 8


def main() -> int:
    import soundfile as sf
    from transformers import pipeline

    manifest = json.loads((CAND / "manifest.json").read_text(encoding="utf-8"))
    # 先按“长度接近 4.5s、安静处更低”排个序
    manifest.sort(key=lambda m: (abs(m["secs"] - 4.5), m["fill_db"]))
    picked = manifest[:PICK]
    OUT.mkdir(parents=True, exist_ok=True)
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device=-1)

    rows = []
    for i, m in enumerate(picked, 1):
        ref = CAND / m["file"]
        audio, sr = sf.read(str(ref))
        try:
            tr = asr({"raw": audio, "sampling_rate": sr}, generate_kwargs={"language": "zh"})
            text = (tr.get("text") or "").strip()
        except Exception as exc:  # noqa: BLE001
            print(f"#{i} 转写失败: {exc}")
            continue
        m["prompt_text"] = text
        print(f"#{i} {m['secs']}s {text[:36]!r}")
        payload = {
            "text": TEXT, "text_lang": "zh", "ref_audio_path": str(ref),
            "prompt_text": text, "prompt_lang": "zh", "text_split_method": "cut5",
            "batch_size": 1, "media_type": "wav", "streaming_mode": False,
            "speed_factor": 1.0, "temperature": 0.9, "top_k": 10, "top_p": 0.9,
        }
        try:
            r = requests.post(GSVI, json=payload, timeout=240)
        except Exception as exc:  # noqa: BLE001
            print("  合成失败:", exc)
            continue
        if r.status_code != 200:
            print("  HTTP", r.status_code, r.text[:120])
            continue
        out = OUT / f"synth_{i:02d}.wav"
        out.write_bytes(r.content)
        rows.append({"ref": m["file"], "synth": out.name, "text": text,
                     "secs": m["secs"], "fill_db": m["fill_db"], "bvid": m["bvid"]})

    (CAND / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    (OUT / "manifest.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    print(f"\n试听包 {len(rows)} 组 → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
