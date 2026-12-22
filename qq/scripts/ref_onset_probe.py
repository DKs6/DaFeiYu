"""挑一条“一开口就是嗓音、不是换气”的参考：看首帧有没有基频。"""
from __future__ import annotations

import sys
from pathlib import Path

import librosa
import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "qq" / "voice_refs" / "lib"
CANDIDATES = ["sub_16.wav", "sub_12.wav", "sb_007.wav", "sub_20.wav",
              "manual_ref02.wav", "sub_00.wav"]


def main() -> int:
    for name in CANDIDATES:
        p = LIB / name
        if not p.exists():
            print(name, "不存在")
            continue
        y, sr = librosa.load(str(p), sr=24000, mono=True)
        head = y[: int(1.0 * sr)]
        f0, voiced, _ = librosa.pyin(head, fmin=70, fmax=600, sr=sr)
        idx = np.where(~np.isnan(f0))[0]
        onset = float(idx[0] * 512 / sr) if len(idx) else -1
        # 前 200ms 的过零率（换气声偏高）
        zcr = float(np.mean(librosa.feature.zero_crossing_rate(y[: int(0.2 * sr)])[0]))
        rms = float(np.mean(librosa.feature.rms(y=y[: int(0.2 * sr)])[0]))
        print(f"{name}: 有声起点 {onset * 1000:.0f}ms | 前200ms ZCR {zcr:.3f} | RMS {rms:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
