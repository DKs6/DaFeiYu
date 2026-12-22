"""A/B compare fine-tuned vs base v4 weights on the same line and reference."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "gsvi" / "ref" / "lib"
OUT = ROOT / "docs" / "voice-audition" / "finetune"
GSVI = "http://127.0.0.1:9880"
TEXT = "今天晚上有点冷，你要不要早点睡"
REF = "manual_ref02.wav"
PROMPT = "来吧，让我们一起，完成这场万众期待的演奏。"
FT = "SoVITS_weights_v4/fururu_e8.pth"
BASE = "GPT_SoVITS/pretrained_models/gsv-v4-pretrained/s2Gv4.pth"


def switch(path: str) -> bool:
    r = requests.get(f"{GSVI}/set_sovits_weights", params={"weights_path": path}, timeout=1200)
    print(f"  切换 {path.split('/')[-1]} → {r.status_code} {str(r.text)[:80]}")
    return r.status_code == 200


def synth(name: str) -> Path | None:
    payload = {
        "text": TEXT, "text_lang": "zh", "ref_audio_path": str(LIB / REF),
        "prompt_text": PROMPT, "prompt_lang": "zh", "text_split_method": "cut5",
        "batch_size": 1, "media_type": "wav", "streaming_mode": False,
        "speed_factor": 1.0, "temperature": 0.9, "top_k": 10, "top_p": 0.9,
    }
    t0 = time.time()
    r = requests.post(f"{GSVI}/tts", json=payload, timeout=600)
    if r.status_code != 200:
        print(f"  {name} 失败 HTTP {r.status_code}: {r.text[:120]}")
        return None
    out = OUT / name
    out.write_bytes(r.content)
    print(f"  {name}: {len(r.content)/1024:.0f}KB  {time.time()-t0:.1f}s")
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    print("1) 微调后")
    if not switch(FT):
        return 1
    a = synth("A_微调后.wav")
    print("2) 微调前（原版 v4）")
    if not switch(BASE):
        return 1
    b = synth("B_微调前.wav")
    print("3) 恢复微调权重")
    switch(FT)
    print("完成:", a, b)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
