"""Build a *verified* reference library: cut → re-transcribe → similarity check.

Whisper chunk timestamps are approximate, so the first attempt produced fragments
and laughter. Here we search ±1.5 s around each candidate start, transcribe every
candidate cut, and keep only the cut whose transcript matches the expected line.

    python scripts/build_ref_lib_v2.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "gsvi" / "ref" / "voice.m4a"
LIB = ROOT / "gsvi" / "ref" / "lib"
FFMPEG = ROOT / "bin" / "ffmpeg.exe"
MANIFEST = LIB / "manifest.json"

# (期望文本, 大概起点, 时长, 情绪)
CANDIDATES = [
    ("用双手的起落去掌控乐曲的间距、力度的平衡，将音符转为我想要的声音", 64.0, 8.5, "serious"),
    ("人是活在安全之下的生物，被恐惧威胁着", 239.0, 7.0, "calm"),
    ("就在这里继续安心等待吧，漫长的等待", 271.0, 6.5, "warm"),
    ("不疼不痒没关系都一样，再靠近一些也好", 480.0, 7.0, "bright"),
    ("来吧，让我们一起完成这场万众期待的演奏", 368.0, 7.0, "bright"),
    ("不要对残星会感到恐惧，静下心来", 333.0, 8.0, "warm"),
    ("你将赋予他们什么意义", 511.0, 6.0, "question"),
    ("我可能会在任意时刻将指挥棒抛出来", 60.0, 8.0, "serious"),
]

OFFSETS = [x / 2 for x in range(-3, 4)]  # -1.5 .. +1.5 step 0.5


def norm(text: str) -> str:
    return re.sub(r"[^\u4e00-\u9fff]", "", text)


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, norm(a), norm(b)).ratio()


def cut(start: float, dur: float, dest: Path) -> None:
    subprocess.run([str(FFMPEG), "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(SRC), "-ss", f"{start:.2f}", "-t", f"{dur:.2f}",
                    "-ar", "32000", "-ac", "1", str(dest)], check=True)


def main() -> int:
    LIB.mkdir(parents=True, exist_ok=True)
    for old in LIB.glob("*.wav"):
        old.unlink()
    import torch
    from transformers import pipeline

    device = 0 if torch.cuda.is_available() else -1
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device=device)
    print("model loaded")

    manifest, idx = [], 0
    for expected, start, dur, emotion in CANDIDATES:
        best = None
        for off in OFFSETS:
            s = max(0.0, start + off)
            tmp = LIB / "_tmp.wav"
            cut(s, dur, tmp)
            text = asr(str(tmp), generate_kwargs={"language": "zh"}).get("text", "").strip()
            score = similarity(expected, text)
            if best is None or score > best[0]:
                best = (score, s, text)
            if score > 0.92:
                break
        score, s, text = best
        print(f"{emotion:9s} {s:6.1f}s  sim={score:.2f}  {text[:34]}")
        if score < 0.5:
            print("   -> 丢弃（对不上）")
            continue
        idx += 1
        name = f"{emotion}_{idx:02d}.wav"
        cut(s, dur, LIB / name)
        manifest.append({
            "file": name,
            "text": text,          # 用"实际听到的"当参考文本，和音频最贴
            "expected": expected,
            "emotion": emotion,
            "start": round(s, 2),
            "duration": dur,
            "similarity": round(score, 3),
        })

    (LIB / "_tmp.wav").unlink(missing_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nkept {len(manifest)} clips -> {MANIFEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
