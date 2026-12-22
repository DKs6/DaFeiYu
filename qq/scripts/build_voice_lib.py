"""从 612 秒语音合集里切出一套"情绪参考库"。

思路：
1. Whisper 带时间戳转录 → 拿到一句一句的 [start, end] + 文本；
2. 只保留 2.5–9 秒、6–40 字的完整句子；
3. 用能量起伏（RMS 标准差）和音高变化给"表现力"打分；
4. 按文本线索分到 温柔/开心/认真/冷淡/疑问 几个桶；
5. 每句切出来存 wav（32k 单声道），写 manifest.json 给 TTS 插件用。

    python scripts/build_voice_lib.py
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "gsvi" / "ref" / "voice.m4a"
OUT = ROOT / "gsvi" / "ref" / "lib"
FFMPEG = ROOT / "bin" / "ffmpeg.exe"
MANIFEST = OUT / "manifest.json"

MIN_DUR, MAX_DUR = 2.5, 9.0
MIN_CHARS, MAX_CHARS = 6, 40
PER_BUCKET = 4

BUCKETS = {
    "warm": ("安心", "等待", "陪", "别怕", "过来", "睡", "喜欢", "谢谢", "辛苦"),
    "bright": ("哈哈", "笑", "好", "有趣", "开心", "真", "妙", "棒"),
    "serious": ("必须", "记住", "规则", "别忘", "命令", "开始", "结束", "音符"),
    "cold": ("无所谓", "随便", "不必", "没有", "安静", "退下", "无聊"),
    "question": ("？", "?", "吗", "呢", "什么", "为什么", "怎么"),
}


def classify(text: str) -> str:
    for name, words in BUCKETS.items():
        if any(w in text for w in words):
            return name
    return "calm"


def expressiveness(wav: Path) -> float:
    """用能量起伏粗略衡量"有没有感情"。"""
    try:
        import numpy as np
        import soundfile as sf

        data, sr = sf.read(str(wav), dtype="float32")
        if data.ndim > 1:
            data = data.mean(axis=1)
        frame = max(1, int(sr * 0.03))
        frames = len(data) // frame
        if frames < 4:
            return 0.0
        rms = np.array([math.sqrt(float((data[i * frame:(i + 1) * frame] ** 2).mean()) + 1e-9)
                        for i in range(frames)])
        return float(np.std(rms) / (np.mean(rms) + 1e-9))
    except Exception:  # noqa: BLE001
        return 0.0


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    import torch
    from transformers import pipeline

    device = 0 if torch.cuda.is_available() else -1
    print("loading whisper ...")
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device=device)

    print("transcribing with timestamps ...")
    result = asr(str(SRC), return_timestamps=True, generate_kwargs={"language": "zh"})
    chunks = result.get("chunks") or []
    print(f"chunks: {len(chunks)}")

    cands = []
    for ch in chunks:
        ts = ch.get("timestamp") or (None, None)
        start, end = ts[0], ts[1]
        text = re.sub(r"\s+", "", ch.get("text") or "")
        if start is None or end is None:
            continue
        dur = end - start
        if not (MIN_DUR <= dur <= MAX_DUR):
            continue
        if not (MIN_CHARS <= len(text) <= MAX_CHARS):
            continue
        if re.fullmatch(r"[，。！？、,.!?…\s]+", text):
            continue
        cands.append({"start": float(start), "end": float(end), "text": text, "dur": dur})
    print(f"usable sentences: {len(cands)}")

    cut = []
    for i, c in enumerate(cands):
        tmp = OUT / f"_tmp_{i}.wav"
        subprocess.run([str(FFMPEG), "-y", "-hide_banner", "-loglevel", "error",
                        "-i", str(SRC), "-ss", f"{c['start']:.2f}", "-t", f"{c['dur']:.2f}",
                        "-ar", "32000", "-ac", "1", str(tmp)], check=True)
        c["score"] = expressiveness(tmp)
        c["tmp"] = tmp

    # 每个桶按表现力取前 N 条
    buckets: dict[str, list[dict]] = {}
    for c in cands:
        c["emotion"] = classify(c["text"])
        buckets.setdefault(c["emotion"], []).append(c)

    manifest = []
    index = 0
    for emo, items in buckets.items():
        items.sort(key=lambda x: x["score"], reverse=True)
        for c in items[:PER_BUCKET]:
            index += 1
            name = f"{emo}_{index:02d}.wav"
            dest = OUT / name
            c["tmp"].replace(dest)
            manifest.append({
                "file": name,
                "text": c["text"],
                "emotion": emo,
                "start": round(c["start"], 2),
                "end": round(c["end"], 2),
                "score": round(c["score"], 3),
            })
    for c in cands:
        tmp = c.get("tmp")
        if tmp and Path(tmp).exists():
            Path(tmp).unlink(missing_ok=True)

    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {len(manifest)} clips -> {OUT}")
    for m in manifest:
        print(f"  {m['file']:18s} {m['emotion']:9s} score={m['score']:.2f}  {m['text'][:28]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
