"""Patch GPT-SoVITS TTS.py: torchaudio.load -> soundfile.

torchaudio 2.9 routes loads through torchcodec (needs FFmpeg shared libs),
which we don't have. soundfile is already installed and handles wav/mp3/flac.

    python scripts/patch_gsvi_audio.py
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "gsvi" / "GPT-SoVITS-main" / "GPT_SoVITS" / "TTS_infer_pack" / "TTS.py"

HELPER = '''

def _load_audio(path):
    """soundfile-based replacement for torchaudio.load (torchaudio 2.9 needs torchcodec)."""
    import soundfile as sf

    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    return torch.from_numpy(data.T.copy()), sr

'''


def main() -> int:
    src = io.open(TARGET, encoding="utf-8").read()
    before = src.count("torchaudio.load(")
    if "_load_audio" not in src:
        idx = src.find("\nclass ")
        if idx < 0:
            raise SystemExit("cannot find a class definition to anchor the helper")
        src = src[:idx] + HELPER + src[idx:]
    src = src.replace("torchaudio.load(", "_load_audio(")
    io.open(TARGET, "w", encoding="utf-8").write(src)
    print(f"patched {TARGET.name}: {before} call(s) rewritten")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
