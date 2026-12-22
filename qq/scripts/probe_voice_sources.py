"""Quick 'is there real silence?' check for candidate videos (BGM detector)."""
from __future__ import annotations

import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "fururu_probe"
FFMPEG = ROOT / "bin" / "ffmpeg.exe"
PY = ROOT / "astrbot" / ".venv" / "Scripts" / "python.exe"
SR = 32000
FRAME = int(SR * 0.03)

CANDIDATES = [
    ("BV1cM8GzhEHi", "Phrolova.EXE"),
    ("BV1ZpuXzSEVm", "语音故事爆料"),
    ("BV1GdtUz7EbD", "组队语音"),
    ("BV1AdYAzEEmu", "陆战全语音包（对照）"),
]


def fetch(bvid: str) -> Path | None:
    wav = CACHE / f"{bvid}.wav"
    if wav.exists() and wav.stat().st_size > 100000:
        return wav
    CACHE.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(PY), "-m", "yt_dlp", "-f", "bestaudio/best", "-x",
                    "--audio-format", "wav", "-o", f"{CACHE}/%(id)s.%(ext)s",
                    "--no-playlist", "--quiet", "--no-warnings",
                    "--ffmpeg-location", str(FFMPEG.parent),
                    f"https://www.bilibili.com/video/{bvid}"],
                   capture_output=True, timeout=600)
    return wav if wav.exists() else None


def analyze(path: Path) -> None:
    mono = path.with_suffix(".mono.wav")
    subprocess.run([str(FFMPEG), "-y", "-i", str(path), "-ac", "1", "-ar", str(SR), str(mono)],
                   capture_output=True, timeout=300)
    with wave.open(str(mono), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    n = len(x) // FRAME
    frames = x[: n * FRAME].reshape(n, FRAME)
    rdb = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-9)
    p10, p50, p95 = np.percentile(rdb, 10), np.percentile(rdb, 50), np.percentile(rdb, 95)
    silent = float((rdb < -45).mean() * 100)
    print(f"  {path.stem}: {len(x)/SR:5.0f}s | 底噪p10={p10:6.1f} 中位={p50:6.1f} 峰值p95={p95:6.1f} "
          f"| <-45dB 占比 {silent:4.1f}%")
    mono.unlink(missing_ok=True)


def main() -> int:
    for bvid, desc in CANDIDATES:
        path = fetch(bvid)
        if not path:
            print(f"  {bvid}: 下载失败")
            continue
        print(f"== {bvid} ({desc})")
        analyze(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
