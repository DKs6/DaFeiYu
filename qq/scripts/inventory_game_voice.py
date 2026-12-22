"""Inventory the extracted game voice pack: speakers by filename, duration, F0 stats."""
from __future__ import annotations

import json
import re
import sys
import wave
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "cache" / "game_voice_pcm"
OUT = ROOT / "cache" / "game_voice_inventory.json"


def f0_mean(x: np.ndarray, sr: int) -> float:
    frame = int(sr * 0.04)
    hop = frame
    vals = []
    for i in range(0, max(1, len(x) - frame), hop * 2):
        seg = x[i:i + frame]
        if len(seg) < frame:
            break
        seg = seg - seg.mean()
        if np.abs(seg).mean() < 0.005:
            continue
        corr = np.correlate(seg, seg, mode="full")[frame - 1:]
        lo, hi = int(sr / 400), min(int(sr / 70), len(corr) - 1)
        if hi <= lo:
            continue
        lag = int(np.argmax(corr[lo:hi]) + lo)
        if lag > 0:
            vals.append(sr / lag)
    return float(np.median(vals)) if vals else 0.0


def main() -> int:
    files = sorted(SRC.glob("*.wav"))
    print(f"文件 {len(files)} 个")
    by_char: dict[str, list] = defaultdict(list)
    rows = []
    for f in files:
        m = re.match(r"zh_vo_([A-Za-z]+)_", f.name)
        char = m.group(1) if m else "unknown"
        with wave.open(str(f), "rb") as w:
            sr = w.getframerate()
            n = w.getnframes()
            ch = w.getnchannels()
            raw = w.readframes(n)
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if ch == 2:
            arr = arr.reshape(-1, 2).mean(axis=1)
        secs = len(arr) / sr
        rms = float(np.sqrt((arr ** 2).mean()))
        f0 = f0_mean(arr, sr) if secs >= 0.6 else 0.0
        by_char[char].append(secs)
        rows.append({"file": f.name, "char": char, "sr": sr, "ch": ch,
                     "secs": round(secs, 2), "rms": round(rms, 4), "f0": round(f0, 1)})

    print("\n按角色（文件名前缀）分组：")
    for char, secs in sorted(by_char.items(), key=lambda kv: -sum(kv[1])):
        print(f"  {char:16s} {len(secs):4d} 个  合计 {sum(secs)/60:5.1f} 分钟  "
              f"时长中位 {np.median(secs):.1f}s  最长 {max(secs):.1f}s")

    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n明细已存 {OUT}")

    # 按角色看 F0 分布，帮忙找弗洛洛
    print("\n各角色 F0 中位（Hz）：")
    by_f0 = defaultdict(list)
    for r in rows:
        if r["f0"] > 0:
            by_f0[r["char"]].append(r["f0"])
    for char, vals in sorted(by_f0.items(), key=lambda kv: -len(kv[1])):
        print(f"  {char:16s} n={len(vals):4d}  F0中位 {np.median(vals):6.1f}  "
              f"p10 {np.percentile(vals,10):6.1f}  p90 {np.percentile(vals,90):6.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
