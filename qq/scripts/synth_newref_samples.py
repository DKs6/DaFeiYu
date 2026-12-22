"""Synthesize samples with the newly screened refs so the user can audition them."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CAND = ROOT / "docs" / "voice-ref-candidates"
OUT = ROOT / "docs" / "voice-audition" / "newrefs"
GSVI = "http://127.0.0.1:9880/tts"
TEXT = "这句话是用新找的参考音频合成的，你听听像不像弗洛洛"


def main() -> int:
    manifest = json.loads((CAND / "manifest.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"候选 {len(manifest)} 条")
    for i, m in enumerate(manifest, 1):
        ref = CAND / m["file"]
        print(f"\n#{i} {ref.name}  {m['secs']}s  安静处 {m['fill_db']}dB")
        payload = {
            "text": TEXT, "text_lang": "zh",
            "ref_audio_path": str(ref), "prompt_text": "", "prompt_lang": "zh",
            "text_split_method": "cut5", "batch_size": 1, "media_type": "wav",
            "streaming_mode": False, "speed_factor": 1.0, "temperature": 0.9,
            "top_k": 10, "top_p": 0.9,
        }
        try:
            r = requests.post(GSVI, json=payload, timeout=240)
        except Exception as exc:  # noqa: BLE001
            print("  请求失败:", exc)
            continue
        if r.status_code != 200:
            print("  HTTP", r.status_code, r.text[:120])
            continue
        out = OUT / f"synth_ref{i:02d}.wav"
        out.write_bytes(r.content)
        print(f"  合成 {len(r.content)/1024:.0f}KB → {out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
