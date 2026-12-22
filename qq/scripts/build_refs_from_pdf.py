"""Build refs from the PDF subtitle transcript: cut each line by its timestamp."""
from __future__ import annotations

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
PDF_TEXT = ROOT / "cache" / "subs_BV1Js8Tz5EyX.json"
SRC = ROOT / "cache" / "fururu" / "BV1Js8Tz5EyX.wav"
FFMPEG = ROOT / "bin" / "ffmpeg.exe"
LIB = ROOT / "gsvi" / "ref" / "lib"
MANIFEST = LIB / "manifest.json"
SR = 32000
MIN_LEN, MAX_LEN = 2.5, 10.0

PAIR = re.compile(r"\((\d{1,2}):(\d{2})\)\s*([^(\n]+)")


def load_audio() -> np.ndarray:
    mono = SRC.with_suffix(".mono32.wav")
    subprocess.run([str(FFMPEG), "-y", "-i", str(SRC), "-ac", "1", "-ar", str(SR), str(mono)],
                   capture_output=True, timeout=600)
    with wave.open(str(mono), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def trim(x: np.ndarray, thr_db: float = -42.0) -> np.ndarray:
    frame = int(SR * 0.02)
    n = len(x) // frame
    if n < 2:
        return x
    rdb = 20 * np.log10(np.sqrt((x[: n * frame].reshape(n, frame) ** 2).mean(axis=1)) + 1e-9)
    keep = np.where(rdb > thr_db)[0]
    if not len(keep):
        return x
    a = max(0, keep[0] * frame - int(SR * 0.08))
    b = min(len(x), (keep[-1] + 1) * frame + int(SR * 0.12))
    return x[a:b]


def main() -> int:
    lines = json.loads(PDF_TEXT.read_text(encoding="utf-8"))
    text = " ".join(lines)
    pairs = []
    for m in PAIR.finditer(text):
        mm, ss, body = int(m.group(1)), int(m.group(2)), m.group(3).strip()
        body = re.sub(r"\s+", "", body).rstrip("，,、")
        if len(body) < 4:
            continue
        pairs.append({"start": mm * 60 + ss, "text": body})
    pairs.sort(key=lambda p: p["start"])
    print(f"解析出 {len(pairs)} 条台词")
    for p in pairs[:5]:
        print(f"  {p['start']:4d}s {p['text'][:34]}")

    x = load_audio()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    have = {m["file"] for m in manifest}
    added = 0
    for i, p in enumerate(pairs):
        start = p["start"]
        end = pairs[i + 1]["start"] if i + 1 < len(pairs) else start + len(p["text"]) / 5.8 + 1.5
        dur = end - start
        if dur < 1.5:
            continue
        a = max(0, int((start - 0.15) * SR))
        b = min(len(x), int((end + 0.02) * SR))
        seg = trim(x[a:b])
        secs = len(seg) / SR
        if not (MIN_LEN <= secs <= MAX_LEN):
            continue
        name = f"sub_{i:02d}.wav"
        if name in have:
            continue
        data = np.clip(seg * 32767, -32767, 32767).astype(np.int16)
        with wave.open(str(LIB / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(data.tobytes())
        manifest.append({"file": name, "text": p["text"], "expected": p["text"],
                         "emotion": "calm", "start": float(start),
                         "duration": round(secs, 2), "source": "BV1Js8Tz5EyX(sub)"})
        added += 1
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(m.get("duration", 0) for m in manifest if m["file"].startswith("sub_"))
    print(f"\n新增 {added} 条，sub_ 参考合计 {total:.1f}s；参考库共 {len(manifest)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
