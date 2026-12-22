"""Check whether the reference audio actually changes the output (i.e. cloning works)."""
from __future__ import annotations

import importlib.util
import sys
import wave
from pathlib import Path

import numpy as np
import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_voice" / "main.py"
spec = importlib.util.spec_from_file_location("voice", PLUGIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

TEXT = "这句用来确认参考音频到底有没有影响音色"
OUT = ROOT / "docs" / "voice-audition"


def synth(ref: Path, prompt: str, speed: float, temp: float) -> bytes:
    payload = {
        "text": TEXT, "text_lang": mod.TEXT_LANG,
        "ref_audio_path": str(ref), "prompt_text": prompt, "prompt_lang": mod.PROMPT_LANG,
        "text_split_method": "cut5", "batch_size": 1, "media_type": "wav",
        "streaming_mode": False, "speed_factor": speed, "temperature": temp,
        "top_k": 10, "top_p": 0.9,
    }
    r = requests.post(mod.GSVI_URL, json=payload, timeout=240)
    return r.content if r.status_code == 200 else b""


def stats(data: bytes, tag: str) -> dict:
    p = OUT / f"feat_{tag}.wav"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    with wave.open(str(p), "rb") as w:
        sr, n = w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if len(x) < sr // 2:
        return {"sr": sr, "sec": 0}
    frame = int(sr * 0.04)
    f0s = []
    for i in range(0, len(x) - frame, frame * 2):
        seg = x[i:i + frame]
        seg = seg - seg.mean()
        if np.abs(seg).mean() < 200:
            continue
        corr = np.correlate(seg, seg, mode="full")[frame - 1:]
        lo, hi = int(sr / 400), int(sr / 70)
        if hi >= len(corr):
            continue
        lag = int(np.argmax(corr[lo:hi]) + lo)
        if lag:
            f0s.append(sr / lag)
    spec = np.abs(np.fft.rfft(x[: min(len(x), sr * 3)]))
    freqs = np.fft.rfftfreq(min(len(x), sr * 3), 1 / sr)
    centroid = float((spec * freqs).sum() / (spec.sum() + 1e-9))
    return {"sr": sr, "sec": len(x) / sr, "f0_mean": float(np.mean(f0s)) if f0s else 0.0,
            "centroid": centroid}


def main() -> int:
    for tag, mood in (("warm", "warm"), ("cold", "cold")):
        ref, prompt, speed, temp = mod.pick_ref(mood)
        data = synth(ref, prompt, speed, temp)
        s = stats(data, tag) if data else {"sec": 0}
        print(f"{tag:5s} ref={ref.name:16s} 时长={s.get('sec', 0):.2f}s "
              f"F0={s.get('f0_mean', 0):.1f}Hz 质心={s.get('centroid', 0):.0f}Hz")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
