"""在同一个进程里起服务、连测两次 /tts、再关掉（验证 + 测稳态延迟）。"""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / "qq" / "rvc" / ".venv310" / "Scripts" / "python.exe"
SVC = ROOT / "qq" / "scripts" / "voice_service.py"
OUT = ROOT / "qq" / "cosyvoice" / "tmp" / "svc-test.wav"
TEXT = "今天天气不错，我们去机房看看那条鱼吧。"


def post(payload: dict):
    req = urllib.request.Request(
        "http://127.0.0.1:9882/tts",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        return resp.status, resp.read(), {k.lower(): v for k, v in resp.headers.items()}


def main() -> int:
    proc = subprocess.Popen([str(PY), str(SVC), "--port", "9882"],
                            cwd=str(ROOT), stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 240
        while time.time() < deadline:
            try:
                with urllib.request.urlopen("http://127.0.0.1:9882/health", timeout=5) as r:
                    if json.loads(r.read()).get("ready"):
                        print("服务就绪")
                        break
            except Exception:  # noqa: BLE001
                time.sleep(3)
        else:
            print("服务没起来")
            return 2
        for run in (1, 2):
            t0 = time.time()
            status, body, hdr = post({"text": TEXT, "rvc": True, "pitch": 0})
            total = time.time() - t0
            OUT.parent.mkdir(parents=True, exist_ok=True)
            OUT.write_bytes(body)
            print(f"第{run}次 HTTP {status} | {len(body) / 1024:.0f}KB | 总 {total:.1f}s | "
                  f"TTS {hdr.get('x-tts-seconds')}s | RVC {hdr.get('x-rvc-seconds')}s")
        print("输出:", OUT)
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:  # noqa: BLE001
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
