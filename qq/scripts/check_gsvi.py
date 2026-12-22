"""Hit the local GSVI TTS with the plugin's own payload to see what comes back."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_voice" / "main.py"
sys.path.insert(0, str(PLUGIN.parent))

import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("voice", PLUGIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

ref_path, prompt, speed, temp = mod.pick_ref("warm")
print("ref:", ref_path)
print("  存在:", ref_path.exists(), "| 大小:", ref_path.stat().st_size if ref_path.exists() else 0)
print("  prompt:", prompt[:40])

payload = {
    "text": "这一句用来确认是不是弗洛洛的声音。",
    "text_lang": mod.TEXT_LANG,
    "ref_audio_path": str(ref_path),
    "prompt_text": prompt,
    "prompt_lang": mod.PROMPT_LANG,
    "text_split_method": "cut5",
    "batch_size": 1,
    "media_type": "wav",
    "streaming_mode": False,
    "speed_factor": speed,
    "temperature": temp,
    "top_k": 10,
    "top_p": 0.9,
}
t0 = time.time()
try:
    r = requests.post(mod.GSVI_URL, json=payload, timeout=180)
    print("status:", r.status_code, "| bytes:", len(r.content), "| 用时:", round(time.time() - t0, 1), "s")
    if r.status_code != 200:
        print("body:", r.text[:300])
    else:
        out = ROOT / "docs" / "voice-audition" / "gsvi_check.wav"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(r.content)
        print("saved:", out)
except Exception as exc:  # noqa: BLE001
    print("EXC:", exc)
