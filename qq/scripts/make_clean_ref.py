"""给 CosyVoice 准备一条“开头没有换气声”的参考音频。"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import soundfile as sf

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REF_DIR = ROOT / "qq" / "voice_refs" / "lib"
SRC = REF_DIR / "sub_16.wav"
DST = REF_DIR / "sub_16_clean.wav"


def onset_index(y: np.ndarray, sr: int, ratio: float = 0.08) -> int:
    win = max(1, int(sr * 0.01))
    env = np.convolve(np.abs(y), np.ones(win) / win, mode="same")
    peak = float(env.max())
    if peak <= 1e-6:
        return 0
    return int(np.argmax(env > peak * ratio))


def main() -> int:
    y, sr = sf.read(str(SRC), dtype="float32", always_2d=True)
    y = y.mean(axis=1)
    idx = onset_index(y, sr)
    limit = int(0.45 * sr)
    trim = idx if 0 < idx <= limit else 0
    y2 = y[trim:]
    # 尾巴也修一下，保留一点余韵
    end = len(y2)
    rx = np.abs(y2[::-1])
    win = max(1, int(sr * 0.01))
    env = np.convolve(rx, np.ones(win) / win, mode="same")
    peak = float(env.max()) or 1.0
    j = int(np.argmax(env > peak * 0.05))
    if 0 < j < int(0.6 * sr):
        end = len(y2) - j
    y2 = y2[:end]
    sf.write(str(DST), y2, sr, subtype="PCM_16")
    print(f"参考裁剪：{len(y) / sr:.2f}s → {len(y2) / sr:.2f}s（去头 {trim / sr * 1000:.0f}ms）")
    print("输出:", DST)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
