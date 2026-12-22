"""对正在运行的新语音服务发一条带语气的请求，存样本并报耗时。"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "qq" / "cosyvoice" / "tmp"
CASES = [
    ("无指令", "", "哦，那你可真厉害。"),
    ("嘲讽", "用略带嘲讽、语速放慢的语气说", "哦，那你可真厉害。"),
]


def main() -> int:
    for name, instruct, text in CASES:
        body = json.dumps({"text": text, "instruct": instruct,
                           "rvc": True, "pitch": 0}).encode()
        req = urllib.request.Request("http://127.0.0.1:9882/tts", data=body,
                                     headers={"Content-Type": "application/json"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=600) as resp:
            wav = resp.read()
            hdr = {k.lower(): v for k, v in resp.headers.items()}
        dt = time.time() - t0
        path = OUT / f"live-{name}.wav"
        path.write_bytes(wav)
        print(f"{name}: {len(wav) / 1024:.0f}KB | 总 {dt:.1f}s | "
              f"TTS {hdr.get('x-tts-seconds')}s | RVC {hdr.get('x-rvc-seconds')}s -> {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
