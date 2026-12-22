"""Generic: build refs from a (pdf transcript, audio) pair. Supports both videos.

    python scripts/build_refs_from_pdf2.py --pdf <pdf> --wav <wav> --prefix radio
"""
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
MIN_LEN, MAX_LEN = 2.5, 10.0

PAIR = re.compile(r"\((\d{1,2}):(\d{2})\)\s*([^(\n]+)")
TS_HMS = re.compile(r"\((\d{1,2}):(\d{2}):(\d{2})\)")


def load_audio(src: Path) -> np.ndarray:
    mono = src.with_suffix(".mono32.wav")
    subprocess.run([str(FFMPEG), "-y", "-i", str(src), "-ac", "1", "-ar", str(SR), str(mono)],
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
    ap.add_argument("--prefix", default="radio")
    ap.add_argument("--source", default="BV1wn8XzyEA4")
    a = ap.parse_args()

    from pypdf import PdfReader

    text = "\n".join((p.extract_text() or "") for p in PdfReader(a.pdf).pages)
    text = re.sub(r"\s+", " ", text)
    pairs = []
    hms = list(TS_HMS.finditer(text))
    if hms:
        for i, m in enumerate(hms):
            start = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
            nxt = hms[i + 1].start() if i + 1 < len(hms) else len(text)
            body = text[m.end():nxt].strip()
            if len(re.sub(r"[^\u4e00-\u9fa5]", "", body)) >= 4:
                pairs.append({"start": start, "text": body})
    else:
        for m in PAIR.finditer(text):
            body = re.sub(r"\s+", "", m.group(3) or "").strip().rstrip("，,、")
            if len(re.sub(r"[^\u4e00-\u9fa5]", "", body)) >= 4:
                pairs.append({"start": int(m.group(1)) * 60 + int(m.group(2)), "text": body})
    pairs.sort(key=lambda p: p["start"])
    print(f"{a.prefix}: 解析出 {len(pairs)} 条台词")
    for p in pairs[:4]:
        print(f"  {p['start']:4d}s {p['text'][:34]}")

    x = load_audio(Path(a.wav))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    have = {m["file"] for m in manifest}
    added, total = 0, 0.0
    for i, p in enumerate(pairs):
        start = p["start"]
        end = (pairs[i + 1]["start"] if i + 1 < len(pairs)
               else start + len(p["text"]) / 5.8 + 1.5)
        if end - start < 1.5:
            continue
        seg = trim(x[max(0, int((start - 0.15) * SR)): min(len(x), int((end + 0.02) * SR))])
        secs = len(seg) / SR
        if not (MIN_LEN <= secs <= MAX_LEN):
            continue
        name = f"{a.prefix}_{i:02d}.wav"
        if name in have:
            continue
        with wave.open(str(LIB / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(np.clip(seg * 32767, -32767, 32767).astype(np.int16).tobytes())
        manifest.append({"file": name, "text": p["text"], "expected": p["text"],
                         "emotion": guess_emotion(p["text"]), "start": float(start),
                         "duration": round(secs, 2), "source": a.source})
        added += 1
        total += secs
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n新增 {added} 条（{total:.1f}s）；参考库共 {len(manifest)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
