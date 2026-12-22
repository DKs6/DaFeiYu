"""Expand the reference library by snapping cuts to silences (no ASR needed).

Whisper timestamps were too loose, so instead of re-transcribing we look for the
nearest pause around each candidate line with ffmpeg's silencedetect, then cut
between two pauses. The prompt text comes from the human-checked transcript list.

    python scripts/build_ref_lib_v3.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "gsvi" / "ref" / "voice.m4a"
LIB = ROOT / "gsvi" / "ref" / "lib"
FFMPEG = ROOT / "bin" / "ffmpeg.exe"
MANIFEST = LIB / "manifest.json"

# (情绪, 台词, 大概起点秒, 大致时长)
CANDIDATES = [
    ("warm", "别急着离开这场雨", 0.5, 6.0),
    ("serious", "演出还没有结束，崔克城的深夜属于狂欢的沟火", 20.0, 8.0),
    ("serious", "在指挥中释放，让音符永远刻下今夜浓郁而温情的一切", 36.0, 9.0),
    ("warm", "直到得到我心中完美的圆掌", 88.0, 7.0),
    ("calm", "红醋莉的味道只有她在我脑海中留下了印象", 102.0, 8.0),
    ("calm", "或许是吃习惯了肉，经过烟火烤之后味道有点像", 120.0, 8.0),
    ("serious", "赫卡特一直站在比试的分岔路口上，他等在那里", 138.0, 8.0),
    ("warm", "她无声地站在那里，提醒我该在这处转折中做出决定", 165.0, 8.0),
    ("cold", "抢贫对残星会的人来说早已习以为常", 210.0, 7.0),
    ("serious", "人是活在安全之下的生物，被恐惧威胁着，一副一切而苟存", 240.0, 8.5),
    ("warm", "你的生日，今天。如果你在期待礼物或者祝福", 268.0, 8.0),
    ("calm", "不要对残星会感到恐惧，静下心来，把脑海中那些噪音去掉", 333.0, 9.0),
    ("bright", "邀请我，没忘记指挥棒的手感吧，与我合奏", 390.0, 8.0),
    ("cold", "现在那些难以忘怀的幽灵般的低声哭泣，却渐渐停了下来", 420.0, 9.0),
    ("bright", "预备拍，起，和拍，准备终止", 450.0, 7.0),
    ("bright", "不疼不痒没关系都一样，再靠近一些也好", 480.0, 7.0),
    ("question", "抵达的前奏，不去看看还有多远", 495.0, 7.0),
    ("question", "你将赋予他们什么意义", 510.0, 6.0),
]

MAX_PER_BUCKET = 4


def silences(start: float, dur: float) -> list[tuple[float, float]]:
    """返回该区间内的静音段 [(silence_start, silence_end)]，绝对时间。"""
    proc = subprocess.run(
        [str(FFMPEG), "-hide_banner", "-ss", f"{max(0.0, start - 3):.2f}", "-t", f"{dur + 6:.2f}",
         "-i", str(SRC), "-af", "silencedetect=n=-33dB:d=0.22", "-f", "null", "-"],
        capture_output=True, timeout=120)
    log = (proc.stderr or b"").decode("utf-8", "replace")
    offset = max(0.0, start - 3)
    starts = [offset + float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [offset + float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    return list(zip(starts, ends))


def snap(start: float, dur: float) -> tuple[float, float] | None:
    """把 [start, start+dur] 调整到两段静音之间。"""
    sil = silences(start, dur)
    if not sil:
        return None
    # 起点：start 之前最近一个静音结束
    before = [e for s, e in sil if e <= start + 0.4]
    # 终点：start+dur 之后最近一个静音开始
    after = [s for s, e in sil if s >= start + dur - 2.0]
    if not before or not after:
        return None
    s0 = max(before)
    e0 = min(after)
    if not (2.5 <= e0 - s0 <= 9.0):
        return None
    return s0, e0 - s0


def cut(s: float, dur: float, dest: Path) -> None:
    subprocess.run([str(FFMPEG), "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(SRC), "-ss", f"{s:.2f}", "-t", f"{dur:.2f}",
                    "-ar", "32000", "-ac", "1", str(dest)], check=True)


def main() -> int:
    LIB.mkdir(parents=True, exist_ok=True)
    existing = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else []
    kept = list(existing)
    counts: dict[str, int] = {}
    for item in kept:
        counts[item["emotion"]] = counts.get(item["emotion"], 0) + 1

    added = 0
    for emotion, text, start, dur in CANDIDATES:
        if counts.get(emotion, 0) >= MAX_PER_BUCKET:
            continue
        span = snap(start, dur)
        if not span:
            print(f"skip  {emotion:9s} {start:6.1f}s  no clean boundary")
            continue
        s, d = span
        counts[emotion] = counts.get(emotion, 0) + 1
        name = f"{emotion}_x{counts[emotion]:02d}.wav"
        cut(s, d, LIB / name)
        kept.append({
            "file": name, "text": text, "emotion": emotion,
            "start": round(s, 2), "duration": round(d, 2), "source": "silence-snap",
        })
        added += 1
        print(f"add   {emotion:9s} {s:6.1f}s +{d:.1f}s  {text[:24]}")

    MANIFEST.write_text(json.dumps(kept, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nadded {added}, total {len(kept)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
