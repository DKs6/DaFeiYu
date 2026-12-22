"""End-to-end test of the A+B+C voice pipeline (no QQ involved)."""
from __future__ import annotations

import asyncio
import importlib.util
import sys
import time
import wave
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_voice" / "main.py"
spec = importlib.util.spec_from_file_location("voice", PLUGIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

TEXT = "因此我觉得这个视频非常有意思，看了27遍都不腻。你也试试？"


async def run() -> None:
    voice = mod.VoiceOnDemand.__new__(mod.VoiceOnDemand)
    voice._gsvi_down_until = 0
    t0 = time.time()
    path = await voice._synth_gsvi(TEXT, mood="warm")
    print("输出:", path, "| 用时:", round(time.time() - t0, 1), "s")
    if not path:
        print("合成失败")
        return
    with wave.open(path, "rb") as w:
        secs = w.getnframes() / float(w.getframerate())
    size = Path(path).stat().st_size
    print(f"时长 {secs:.2f}s | {size/1024:.0f}KB")
    out = ROOT / "docs" / "voice-audition" / "abc_test.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(Path(path).read_bytes())
    print("已另存:", out)
    print("口语化后:", mod.speechify(TEXT))


if __name__ == "__main__":
    asyncio.run(run())
