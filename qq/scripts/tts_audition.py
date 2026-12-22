"""Generate voice audition clips so you can pick the timbre by ear.

Edge TTS only ships 8 zh-CN voices in 2026 (Xiaoxiao/Xiaoyi + 2 dialect + 4 male),
so the "弗洛洛" feel has to come from slowing Xiaoxiao down and lowering pitch.

    python scripts/tts_audition.py
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import edge_tts

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "voice-audition"
TEXT = "……你来了。别急着说话，先听——这一段的休止符，是留给你的。"
PROXY = os.environ.get("https_proxy") or os.environ.get("http_proxy")

CANDIDATES = {
    "01-xiaoxiao-calm": ("zh-CN-XiaoxiaoNeural", "-10%", "-3Hz"),
    "02-xiaoxiao-low": ("zh-CN-XiaoxiaoNeural", "-16%", "-6Hz"),
    "03-xiaoxiao-mid": ("zh-CN-XiaoxiaoNeural", "-12%", "-1Hz"),
    "04-xiaoyi-slow": ("zh-CN-XiaoyiNeural", "-20%", "-8Hz"),
}


async def synth(name: str, voice: str, rate: str, pitch: str) -> None:
    dest = OUT / f"{name}.mp3"
    await edge_tts.Communicate(text=TEXT, voice=voice, rate=rate, pitch=pitch,
                               proxy=PROXY).save(str(dest))
    print(f"  {dest.name:24s} {voice:22s} rate={rate:5s} pitch={pitch:5s} "
          f"{dest.stat().st_size/1024:.0f} KB")


async def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"proxy: {PROXY or '(direct)'}")
    for name, (voice, rate, pitch) in CANDIDATES.items():
        try:
            await synth(name, voice, rate, pitch)
        except Exception as exc:  # noqa: BLE001
            print(f"  {name}: FAIL {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
