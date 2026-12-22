"""Split long subtitle lines into usable 3-10s refs, allocating time by character count."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
FFMPEG = ROOT / "bin" / "ffmpeg.exe"
LIB = ROOT / "gsvi" / "ref" / "lib"
MANIFEST = LIB / "manifest.json"
SR = 32000
MIN_LEN, MAX_LEN = 3.0, 10.0
PAIR = re.compile(r"\((\d{1,2}):(\d{2})\)\s*([^(\n]+)")
SPLIT = re.compile(r"(?<=[。！？；…])")


def load_audio(src: Path) -> np.ndarray:
    mono = src.with_suffix(".mono32.wav")
    subprocess.run([str(FFMPEG), "-y", "-i", str(src), "-ac", "1", "-ar", str(SR), str(mono)],
                   capture_output=True, timeout=600)
    with wave.open(str(mono), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def trim(x: np.ndarray, thr: float = -42.0) -> np.ndarray:
    frame = int(SR * 0.02)
    n = len(x) // frame
    if n < 2:
        return x
    rdb = 20 * np.log10(np.sqrt((x[: n * frame].reshape(n, frame) ** 2).mean(axis=1)) + 1e-9)
    keep = np.where(rdb > thr)[0]
    if not len(keep):
        return x
    a = max(0, keep[0] * frame - int(SR * 0.08))
    b = min(len(x), (keep[-1] + 1) * frame + int(SR * 0.12))
    return x[a:b]


def guess_emotion(text: str) -> str:
    if "？" in text or "吗" in text or "呢" in text:
        return "question"
    if "！" in text or "吧" in text:
        return "warm"
    return "calm"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--wav", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--source", required=True)
    a = ap.parse_args()

    from pypdf import PdfReader

    text = re.sub(r"\s+", " ", "\n".join((p.extract_text() or "") for p in PdfReader(a.pdf).pages))
    stamps = [(int(m.group(1)) * 60 + int(m.group(2)), m.group(3)) for m in PAIR.finditer(text)]
    print(f"{a.prefix}: {len(stamps)} 条整句")

    x = load_audio(Path(a.wav))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    have = {m["file"] for m in manifest}
    added, total, n = 0, 0.0, 0
    for i, (start, body) in enumerate(stamps):
        body = re.sub(r"\s+", "", body or "").strip()
        if not body:
            continue
        end = stamps[i + 1][0] if i + 1 < len(stamps) else start + len(body) / 5.8 + 1.5
        span = max(1.0, end - start)
        pieces = [p for p in SPLIT.split(body) if p.strip()]
        chars = [max(1, len(re.sub(r"[^\u4e00-\u9fa5]", "", p))) for p in pieces]
        tot = sum(chars) or 1
        t = start
        for piece, c in zip(pieces, chars):
            d = span * c / tot
            s0, s1 = t, t + d
            t = s1
            if d < MAX_LEN * 0.55:
                continue
            seg = trim(x[max(0, int((s0 - 0.1) * SR)): min(len(x), int((s1 + 0.05) * SR))])
            secs = len(seg) / SR
            if not (MIN_LEN <= secs <= MAX_LEN):
                continue
            n += 1
            name = f"{a.prefix}_{n:03d}.wav"
            if name in have:
                continue
            with wave.open(str(LIB / name), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes(np.clip(seg * 32767, -32767, 32767).astype(np.int16).tobytes())
            manifest.append({"file": name, "text": piece.strip(), "expected": piece.strip(),
                             "emotion": guess_emotion(piece), "start": float(s0),
                             "duration": round(secs, 2), "source": a.source})
            added += 1
            total += secs
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"新增 {added} 条（{total:.1f}s）；参考库共 {len(manifest)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
