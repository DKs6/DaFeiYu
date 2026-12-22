"""Call the local GPT-SoVITS api_v2 with the 弗洛洛 reference and save a wav.

    python scripts/gsvi_tts_test.py "……你来了。"
"""
from __future__ import annotations

import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "gsvi" / "ref" / "phrolova.wav"
PROMPT = "比如说，该警惕的人是我。我一路带来的那朵花，是连接此世与彼岸的入口。"
OUT = ROOT / "docs" / "voice-audition"


def main(text: str) -> int:
    payload = {
        "text": text,
        "text_lang": "zh",
        "ref_audio_path": str(REF),
        "prompt_text": PROMPT,
        "prompt_lang": "zh",
        "text_split_method": "cut5",
        "batch_size": 1,
        "media_type": "wav",
        "streaming_mode": False,
    }
    r = requests.post("http://127.0.0.1:9880/tts", json=payload, timeout=300)
    print("HTTP", r.status_code, r.headers.get("content-type"), len(r.content), "bytes")
    if r.status_code != 200:
        print(r.text[:500])
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / "florlo-gsvi.wav"
    dest.write_bytes(r.content)
    print("saved", dest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "……你来了。别急着说话，先听。"))
