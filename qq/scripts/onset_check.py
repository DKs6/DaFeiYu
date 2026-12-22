"""测一段音频开头有多少“低能量段”（换气声），以及不同阈值下的起点。"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import soundfile as sf

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
FILES = ["qq/cosyvoice/tmp/step-rvc.wav", "qq/cosyvoice/tmp/ab-cosy-rvc.wav"]


def main() -> int:
    for rel in FILES:
        p = ROOT / rel
        if not p.exists():
            print(rel, "不存在")
            continue
        y, sr = sf.read(str(p), dtype="float32", always_2d=True)
        y = y.mean(axis=1)
        win = max(1, int(sr * 0.01))
        env = np.convolve(np.abs(y), np.ones(win) / win, mode="same")
        peak = float(env.max())
        line = [f"{p.name}: {len(y) / sr:.2f}s peak={peak:.3f}"]
        for ratio in (0.05, 0.08, 0.12, 0.2):
            idx = int(np.argmax(env > peak * ratio))
            line.append(f"{int(ratio * 100)}%→{idx / sr * 1000:.0f}ms")
        print(" | ".join(line))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
