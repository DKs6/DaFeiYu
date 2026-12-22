"""Synthesize a sample with a chosen reference audio (for A/B voice comparison).

    python scripts/gsvi_sample.py <ref.wav> "<prompt text>" <out.mp3> ["<text>"]
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
FFMPEG = ROOT / "bin" / "ffmpeg.exe"
DEFAULT_TEXT = "……你来了。别急着说话，先听——这一段的休止符，是留给你的。"


def main(ref: str, prompt: str, out: str, text: str) -> int:
    payload = {
        "text": text,
        "text_lang": "zh",
        "ref_audio_path": str((ROOT / ref).resolve() if not Path(ref).is_absolute() else Path(ref)),
        "prompt_text": prompt,
        "prompt_lang": "zh",
        "text_split_method": "cut5",
        "batch_size": 1,
        "media_type": "wav",
        "streaming_mode": False,
    }
    r = requests.post("http://127.0.0.1:9880/tts", json=payload, timeout=300)
    if r.status_code != 200:
        print(f"HTTP {r.status_code} {r.text[:300]}")
        return 1
    out_path = ROOT / out
    wav_path = out_path.with_suffix(".wav")
    mp3_path = out_path.with_suffix(".mp3")
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    wav_path.write_bytes(r.content)
    subprocess.run([str(FFMPEG), "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(wav_path), "-codec:a", "libmp3lame", "-b:a", "96k", str(mp3_path)],
                   check=True)
    print(f"OK {wav_path.name} ({len(r.content)/1024:.0f} KB) -> {mp3_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2], sys.argv[3],
                          sys.argv[4] if len(sys.argv) > 4 else DEFAULT_TEXT))
