"""Standalone edge-tts smoke test: text -> mp3 -> wav, no AstrBot involved.

    python scripts/tts_test.py "在吗，我是大肥鱼"
"""
from __future__ import annotations

import asyncio
import shutil
import subprocess
import sys
import time
from pathlib import Path

import edge_tts
import imageio_ffmpeg

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "bin"
VOICE = "zh-CN-XiaoyiNeural"


def ensure_ffmpeg() -> Path:
    BIN.mkdir(exist_ok=True)
    dest = BIN / "ffmpeg.exe"
    if not dest.exists():
        src = Path(imageio_ffmpeg.get_ffmpeg_exe())
        shutil.copy2(src, dest)
        print(f"ffmpeg: {src} -> {dest}")
    return dest


async def main(text: str) -> int:
    ff = ensure_ffmpeg()
    tmp = ROOT / "data" / "temp"
    tmp.mkdir(parents=True, exist_ok=True)
    mp3 = tmp / "tts_test.mp3"
    wav = tmp / "tts_test.wav"
    t0 = time.time()
    await edge_tts.Communicate(text=text, voice=VOICE).save(str(mp3))
    print(f"mp3: {mp3.stat().st_size/1024:.1f} KB in {time.time()-t0:.1f}s")
    subprocess.run([str(ff), "-y", "-i", str(mp3), "-acodec", "pcm_s16le",
                    "-ar", "24000", "-ac", "1", str(wav)],
                   check=True, capture_output=True)
    print(f"wav: {wav.stat().st_size/1024:.1f} KB")
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "在吗，我是大肥鱼")))
