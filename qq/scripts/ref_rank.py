"""在所有参考里找“开口即人声、没有换气”的候选。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import librosa
import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "qq" / "voice_refs" / "lib"
MANIFEST = LIB / "manifest.json"


def main() -> int:
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = []
    for it in items:
        p = LIB / it["file"]
        if not p.exists():
            continue
        y, sr = librosa.load(str(p), sr=24000, mono=True)
        if len(y) < sr * 2.5:
            continue
        f0, _, _ = librosa.pyin(y[: int(1.0 * sr)], fmin=70, fmax=600, sr=sr)
        idx = np.where(~np.isnan(f0))[0]
        if not len(idx):
            continue
        onset = float(idx[0] * 512 / sr)
        zcr = float(np.mean(librosa.feature.zero_crossing_rate(y[: int(0.2 * sr)])[0]))
        rms = float(np.mean(librosa.feature.rms(y=y[: int(0.2 * sr)])[0]))
        rows.append((onset, zcr, rms, it["file"], len(it["text"]), round(it["duration"], 2),
                     it.get("emotion", "")))
    rows.sort(key=lambda r: (r[0] + r[1] * 2))
    print("起点(ms) ZCR RMS 文件 文本字数 时长 情绪")
    for r in rows[:12]:
        print(f"{r[0] * 1000:5.0f} {r[1]:.3f} {r[2]:.3f} {r[3]:18s} {r[4]:3d} {r[5]:5.2f} {r[6]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
