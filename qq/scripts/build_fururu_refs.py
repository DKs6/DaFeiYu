"""Download 弗洛洛 voice videos, cut clean reference clips, score them.

    python scripts/build_fururu_refs.py            # 默认这批候选
    python scripts/build_fururu_refs.py --only BV1ihbdz6EjH
"""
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
OUT = ROOT / "docs" / "voice-ref-candidates"
FFMPEG = ROOT / "bin" / "ffmpeg.exe"
PY = ROOT / "astrbot" / ".venv" / "Scripts" / "python.exe"

SOURCES = [
    ("BV1AdYAzEEmu", "弗洛洛陆战全语音包（提取，较干净）"),
    ("BV1pHK167E7C", "弗洛洛陆战语音包 V2（提取）"),
    ("BV1Bi38z8ELT", "抽奖式语音播放"),
    ("BV1ihbdz6EjH", "抽取语音"),
]

SR = 32000
FRAME = int(SR * 0.03)      # 30ms
MIN_LEN, MAX_LEN = 2.0, 6.0
MAX_KEEP = 10


def download(bvid: str) -> Path | None:
    wav = CACHE / f"{bvid}.wav"
    if wav.exists():
        return wav
    CACHE.mkdir(parents=True, exist_ok=True)
    cmd = [str(PY), "-m", "yt_dlp", "-f", "bestaudio/best", "-x",
           "--audio-format", "wav", "-o", f"{CACHE}/%(id)s.%(ext)s",
           "--no-playlist", "--quiet", "--no-warnings",
           "--ffmpeg-location", str(FFMPEG.parent),
           f"https://www.bilibili.com/video/{bvid}"]
    print("  下载", bvid, "…")
    r = subprocess.run(cmd, capture_output=True, timeout=600)
    if not wav.exists():
        print("   失败:", (r.stderr or b"").decode("utf-8", "replace")[-200:])
        return None
    return wav


def to_mono(path: Path) -> np.ndarray:
    """ffmpeg 转 32k 单声道，读成 float。"""
    tmp = path.with_suffix(".mono.wav")
    subprocess.run([str(FFMPEG), "-y", "-i", str(path), "-ac", "1", "-ar", str(SR),
                    str(tmp)], capture_output=True, timeout=300)
    with wave.open(str(tmp), "rb") as w:
        raw = w.readframes(w.getnframes())
    tmp.unlink(missing_ok=True)
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def db(x: float) -> float:
    return 20 * np.log10(max(x, 1e-9))


def segments(x: np.ndarray) -> list[tuple[int, int, float, float]]:
    """按能量切出说话段，返回 (start, end, rms_db, pause_fill_db)。"""
    n = len(x) // FRAME
    frames = x[: n * FRAME].reshape(n, FRAME)
    rms = np.sqrt((frames ** 2).mean(axis=1)) + 1e-9
    rdb = 20 * np.log10(rms)
    floor = float(np.percentile(rdb, 10))
    thr = max(floor + 8, -45.0)
    speech = rdb > thr
    out = []
    i = 0
    while i < n:
        if not speech[i]:
            i += 1
            continue
        j = i
        while j < n and speech[j]:
            j += 1
        # 合并不超过 0.25s 的气口
        if out and i * FRAME - out[-1][1] < int(SR * 0.25):
            out[-1] = (out[-1][0], j * FRAME)
        else:
            out.append((i * FRAME, j * FRAME))
        i = j
    res = []
    for s, e in out:
        chunk = x[s:e]
        dur = len(chunk) / SR
        if dur < MIN_LEN:
            continue
        # 太长就切成 3-4s
        if dur > MAX_LEN:
            step = int(SR * 3.5)
            for k in range(0, len(chunk) - int(SR * MIN_LEN), step):
                piece = chunk[k:k + int(SR * MAX_LEN)]
                if len(piece) / SR >= MIN_LEN:
                    res.append((s + k, s + k + len(piece), db(np.sqrt((piece ** 2).mean())),
                                _pause_fill(x, s + k, s + k + len(piece), thr)))
        else:
            res.append((s, e, db(np.sqrt((chunk ** 2).mean())),
                        _pause_fill(x, s, e, thr)))
    return res


def _pause_fill(x: np.ndarray, s: int, e: int, thr: float) -> float:
    """段内"安静处"的平均能量：有 BGM 时这里不会真的安静。"""
    chunk = x[s:e]
    n = len(chunk) // FRAME
    if n < 3:
        return -90.0
    frames = chunk[: n * FRAME].reshape(n, FRAME)
    rdb = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-9)
    quiet = rdb[rdb < thr]
    return float(np.median(quiet)) if len(quiet) >= 2 else -90.0


def score(rms_db: float, fill_db: float, secs: float) -> float:
    """越大越好：响度适中、安静处真安静、长度接近 4s。"""
    s = 0.0
    s -= abs(rms_db - (-18.0)) * 0.8            # 目标 -18dBFS
    s -= max(0.0, fill_db + 45.0) * 1.2         # 安静处应当 < -45dB
    s -= abs(secs - 4.0) * 1.5
    return s


def main(argv: list[str]) -> int:
    only = None
    if "--only" in argv:
        only = argv[argv.index("--only") + 1]
    OUT.mkdir(parents=True, exist_ok=True)
    picked = []
    for bvid, desc in SOURCES:
        if only and bvid != only:
            continue
        wav = download(bvid)
        if not wav:
            continue
        x = to_mono(wav)
        segs = segments(x)
        print(f"  {bvid}: {len(x)/SR:.0f}s → {len(segs)} 段")
        for idx, (s, e, rms_db, fill_db) in enumerate(segs):
            secs = (e - s) / SR
            print(f"    #{idx} {secs:4.1f}s RMS={rms_db:6.1f} 安静处={fill_db:6.1f}")
            if fill_db > -36:          # 背景不干净，丢掉
                continue
            if rms_db < -34 or rms_db > -6:
                continue
            picked.append({
                "bvid": bvid, "desc": desc, "idx": idx,
                "start": s / SR, "end": e / SR, "secs": secs,
                "rms_db": float(round(rms_db, 1)), "fill_db": float(round(fill_db, 1)),
                "score": float(round(score(rms_db, fill_db, secs), 2)), "x": x[s:e],
            })
    picked.sort(key=lambda r: -r["score"])
    keep = picked[:MAX_KEEP]
    manifest = []
    for i, p in enumerate(keep, 1):
        name = f"ref_{i:02d}_{p['bvid']}_{int(p['start'])}s.wav"
        path = OUT / name
        data = np.clip(p["x"] * 32767, -32767, 32767).astype(np.int16)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(data.tobytes())
        manifest.append({
            "bvid": p["bvid"], "desc": p["desc"], "start": float(round(float(p["start"]), 2)),
            "secs": float(round(float(p["secs"]), 2)), "rms_db": float(p["rms_db"]),
            "fill_db": float(p["fill_db"]), "score": float(p["score"]), "file": name,
        })
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n保留 {len(keep)} 条 → {OUT}")
    for m in manifest:
        print(f"  {m['file']}  {m['secs']:.1f}s  RMS {m['rms_db']}dB  安静处 {m['fill_db']}dB  "
              f"score {m['score']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
