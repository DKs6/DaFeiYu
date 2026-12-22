"""Reproduce / test GPT-SoVITS degeneration on short conversational lines."""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "gsvi" / "ref" / "lib"
URL = "http://127.0.0.1:9880/tts"

CASES = [
    ("warm_03.wav", "就在这里继续安心等待吧，漫长的等待。", "喂，听见没？我说那句话是给你的。", dict(temperature=1.06, top_k=15, top_p=0.95)),
    ("warm_03.wav", "就在这里继续安心等待吧，漫长的等待。", "喂，听见没？我说那句话是给你的。", dict(temperature=0.85, top_k=8, top_p=0.9)),
    ("calm_02.wav", "瞧，人是活在安全之下的生物，被恐惧威胁着。", "喂，听见没？我说那句话是给你的。", dict(temperature=0.8, top_k=5, top_p=0.85)),
]


def synth(ref: str, prompt: str, text: str, params: dict) -> tuple[int, float]:
    body = json.dumps({
        "text": text, "text_lang": "zh",
        "ref_audio_path": str(LIB / ref), "prompt_text": prompt, "prompt_lang": "zh",
        "text_split_method": "cut5", "media_type": "wav", "streaming_mode": False,
        **params,
    }).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = resp.read()
    return len(data), max(0.0, (len(data) - 44) / 64000.0)


def main() -> int:
    for ref, prompt, text, params in CASES:
        try:
            n, secs = synth(ref, prompt, text, params)
        except Exception as exc:  # noqa: BLE001
            print(f"{ref} {params} -> ERR {exc}")
            continue
        expect = len(text) * 0.22
        flag = "DEGENERATE" if secs > max(4.0, expect * 2.5) else "ok"
        print(f"{ref:14s} {params} -> {secs:5.2f}s (expected ~{expect:.1f}s) {flag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
