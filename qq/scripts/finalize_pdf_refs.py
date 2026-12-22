"""Assign emotions to the PDF-derived refs and synthesize audition samples."""
from __future__ import annotations

import json
import random
import sys
import wave
from pathlib import Path

import numpy as np
import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "gsvi" / "ref" / "lib"
MANIFEST = LIB / "manifest.json"
OUT = ROOT / "docs" / "voice-audition" / "pdf_refs"
GSVI = "http://127.0.0.1:9880/tts"
TEXT = "这句是用官方语音合集的片段当参考合成的，你听听像不像"
SR = 32000


def guess_emotion(text: str) -> str:
    if "？" in text or "吗" in text or "呢" in text:
        return "question"
    if "！" in text or "吧" in text:
        return "warm"
    if "…" in text:
        return "calm"
    return "calm"


def energy(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return float(np.sqrt((x ** 2).mean()))


def main() -> int:
    rows = json.loads(MANIFEST.read_text(encoding="utf-8"))
    changed = 0
    for r in rows:
        if r["file"].startswith("sub_"):
            e = guess_emotion(r.get("text", ""))
            if r.get("emotion") != e:
                r["emotion"] = e
                changed += 1
    MANIFEST.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    from collections import Counter
    print("情绪分布:", dict(Counter(r.get("emotion") for r in rows)))
    print(f"重新分配 {changed} 条")

    subs = [r for r in rows if r["file"].startswith("sub_")]
    random.seed(7)
    picks = random.sample(subs, min(6, len(subs)))
    OUT.mkdir(parents=True, exist_ok=True)
    ok = 0
    for i, r in enumerate(picks, 1):
        payload = {
            "text": TEXT, "text_lang": "zh", "ref_audio_path": str(LIB / r["file"]),
            "prompt_text": r["text"], "prompt_lang": "zh", "text_split_method": "cut5",
            "batch_size": 1, "media_type": "wav", "streaming_mode": False,
            "speed_factor": 1.0, "temperature": 0.9, "top_k": 10, "top_p": 0.9,
        }
        try:
            resp = requests.post(GSVI, json=payload, timeout=240)
        except Exception as exc:  # noqa: BLE001
            print(f"  {r['file']} 失败: {exc}")
            continue
        if resp.status_code != 200:
            print(f"  {r['file']} HTTP {resp.status_code}: {resp.text[:100]}")
            continue
        (OUT / f"synth_{i:02d}.wav").write_bytes(resp.content)
        ok += 1
        print(f"  {r['file']} ({r['duration']}s) → synth_{i:02d}.wav | {r['text'][:24]}")
    print(f"\n生成 {ok} 个试听样本 → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
