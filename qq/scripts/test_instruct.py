"""对比：同一句话 有指令 / 无指令，时长差多少（差太多=指令被念进去了）。"""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import soundfile as sf

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / "qq" / "rvc" / ".venv310" / "Scripts" / "python.exe"
TEXT = "喜欢姐姐就多说两句，听话，一会儿吃饭。"
OUT = ROOT / "qq" / "cosyvoice" / "tmp"


def wait_ready(port: int, timeout: float = 360) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                if json.loads(r.read()).get("ready"):
                    return True
        except Exception:  # noqa: BLE001
            time.sleep(3)
    return False


def post(port: int, payload: dict) -> tuple[int, bytes, dict]:
    req = urllib.request.Request(f"http://127.0.0.1:{port}/tts",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as resp:
        return resp.status, resp.read(), {k.lower(): v for k, v in resp.headers.items()}


def main() -> int:
    port = 9884
    svc = subprocess.Popen([str(PY), str(ROOT / "qq" / "scripts" / "voice_service.py"),
                            "--port", str(port)], cwd=str(ROOT),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_ready(port):
            print("服务没起来")
            return 2
        for tag, payload in (
            ("no_instruct", {"text": TEXT, "rvc": True}),
            ("instruct", {"text": TEXT, "instruct": "用轻快的语气说", "rvc": True}),
        ):
            t0 = time.time()
            status, body, hdr = post(port, payload)
            path = OUT / f"instr-{tag}.wav"
            path.write_bytes(body)
            info = sf.info(str(path))
            print(f"{tag}: HTTP {status} | {info.duration:.2f}s | "
                  f"TTS {hdr.get('x-tts-seconds')}s | RVC {hdr.get('x-rvc-seconds')}s")
    finally:
        svc.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
