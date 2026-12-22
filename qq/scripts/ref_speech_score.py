"""看参考开头 300ms 是“人声”还是“音效/嘟声”。

指标：
  f0 变化（人声会变调，嘟声几乎不变）
  谱通量（人声每帧都在变，音效很稳）
  谱平坦度（噪声高，纯音低）
"""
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
DUR = 0.35


def measure(path: Path) -> dict | None:
    y, sr = librosa.load(str(path), sr=24000, mono=True)
    if len(y) < sr:
        return None
    seg = y[: int(DUR * sr)]
    f0, _, _ = librosa.pyin(seg, fmin=70, fmax=600, sr=sr)
    f0v = f0[~np.isnan(f0)]
    if len(f0v) < 5:
        return None
    f0_std = float(np.std(f0v)) / max(1.0, float(np.mean(f0v)))
    S = np.abs(librosa.stft(seg, n_fft=512, hop_length=128))
    flux = float(np.mean(np.abs(np.diff(S, axis=1))))
    flat = float(np.mean(librosa.feature.spectral_flatness(S=S)))
    return {"f0_cv": f0_std, "flux": flux, "flat": flat}


def main(argv: list[str]) -> int:
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = []
    for it in items:
        p = LIB / it["file"]
        if not p.exists():
            continue
        m = measure(p)
        if not m:
            continue
        # 人声：f0 有变化、谱通量大；嘟声：f0 几乎不变、通量小
        score = m["f0_cv"] * 10 + m["flux"] * 5
        rows.append((score, it["file"], len(it["text"]), round(it["duration"], 2),
                     m["f0_cv"], m["flux"], m["flat"]))
    rows.sort(reverse=True)
    print("分数 文件 字数 时长 f0变异 谱通量 平坦度")
    for r in rows[:12]:
        print(f"{r[0]:5.2f} {r[1]:18s} {r[2]:3d} {r[3]:5.2f} {r[4]:.3f} {r[5]:.2f} {r[6]:.3f}")
    print("--- 当前用的 rd_012 ---")
    m = measure(LIB / "rd_012.wav")
    print(m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
