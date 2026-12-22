"""Slice the clean videos into training segments, splitting long continuous speech too."""
from __future__ import annotations

import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "fururu"
OUT = ROOT / "cache" / "ft_slices"
FFMPEG = ROOT / "bin" / "ffmpeg.exe"
BVIDS = ["BV1Js8Tz5EyX", "BV1wn8XzyEA4"]
SR = 32000
FRAME = int(SR * 0.03)
MIN_LEN, MAX_LEN = 3.0, 8.0


def load(bvid: str) -> np.ndarray:
    src = CACHE / f"{bvid}.wav"
    mono = CACHE / f"{bvid}.mono16k.wav"
    subprocess.run([str(FFMPEG), "-y", "-i", str(src), "-ac", "1", "-ar", str(SR), str(mono)],
                   capture_output=True, timeout=300)
    with wave.open(str(mono), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def runs(x: np.ndarray) -> list[tuple[int, int]]:
    n = len(x) // FRAME
    rdb = 20 * np.log10(np.sqrt((x[: n * FRAME].reshape(n, FRAME) ** 2).mean(axis=1)) + 1e-9)
    thr = max(float(np.percentile(rdb, 10)) + 8, -45.0)
    speech = rdb > thr
    out: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if not speech[i]:
            i += 1
            continue
        j = i
        while j < n and speech[j]:
            j += 1
        if out and i * FRAME - out[-1][1] < int(SR * 0.6):
            out[-1] = (out[-1][0], j * FRAME)
        else:
            out.append((i * FRAME, j * FRAME))
        i = j
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("seg_*.wav"):
        old.unlink()
    manifest = []
    n = 0
    for bvid in BVIDS:
        x = load(bvid)
        rr = runs(x)
        kept = 0
        for s, e in rr:
            dur = (e - s) / SR
            if dur < 1.0:
                continue
            # 长句切成 4-8 秒
            step = int(SR * MAX_LEN)
            pos = s
            while pos < e:
                piece_end = min(pos + step, e)
                if (piece_end - pos) / SR < MIN_LEN:
                    if manifest and manifest[-1]["bvid"] == bvid:
                        break
                    break
                n += 1
                name = f"seg_{n:04d}.wav"
                data = np.clip(x[pos:piece_end] * 32767, -32767, 32767).astype(np.int16)
                with wave.open(str(OUT / name), "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(SR)
                    w.writeframes(data.tobytes())
                manifest.append({"file": name, "bvid": bvid,
                                 "start": round(pos / SR, 2),
                                 "secs": round((piece_end - pos) / SR, 2)})
                kept += 1
                pos = piece_end
        print(f"{bvid}: {len(rr)} 段语音 → 切出 {kept}")
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    total = sum(m["secs"] for m in manifest)
    print(f"\n共 {len(manifest)} 段，合计 {total/60:.1f} 分钟 → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
