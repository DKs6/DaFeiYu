"""Exercise the voice plugin's ref selection + synthesis + sanity check for every mood."""
from __future__ import annotations

import importlib.util
import sys
import time
import wave
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_voice" / "main.py"
spec = importlib.util.spec_from_file_location("voice", PLUGIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

TEXT = "这句用来确认音色是不是弗洛洛，顺便看看时长对不对"
OUT = ROOT / "docs" / "voice-audition"


def synth(ref_path: Path, prompt: str, speed: float, temp: float) -> tuple[bytes, float]:
    payload = {
        "text": TEXT, "text_lang": mod.TEXT_LANG,
        "ref_audio_path": str(ref_path), "prompt_text": prompt, "prompt_lang": mod.PROMPT_LANG,
        "text_split_method": "cut5", "batch_size": 1, "media_type": "wav",
        "streaming_mode": False, "speed_factor": speed, "temperature": temp,
        "top_k": 10, "top_p": 0.9,
    }
    t0 = time.time()
    r = requests.post(mod.GSVI_URL, json=payload, timeout=240)
    return r.content if r.status_code == 200 else b"", time.time() - t0


def secs(data: bytes) -> float:
    tmp = OUT / "_tmp.wav"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_bytes(data)
    try:
        with wave.open(str(tmp), "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except Exception:  # noqa: BLE001
        return 0.0


def main() -> int:
    lib = mod.load_lib()
    print(f"参考库条目: {len(lib)}")
    for mood in ("warm", "calm", "serious", "bright", "question", "cold"):
        ref, prompt, speed, temp = mod.pick_ref(mood)
        data, cost = synth(ref, prompt, speed, temp)
        dur = secs(data) if data else 0.0
        suspect = mod.VoiceOnDemand._suspect(str(OUT / "_tmp.wav"), TEXT) if data else True
        print(f"{mood:9s} ref={ref.name:18s} {len(data)/1024:7.1f}KB {dur:5.2f}s "
              f"cost={cost:4.1f}s suspect={suspect}")
        if data:
            (OUT / f"check_{mood}.wav").write_bytes(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
