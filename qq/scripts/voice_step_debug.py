"""一句话从 TTS 到 RVC 的逐步时长检查（服务日志可见）。"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import soundfile as sf

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / "qq" / "rvc" / ".venv310" / "Scripts" / "python.exe"
TEXT = "那个，说了最后一句。行吧，这个也给你，别再要了。"
OUT = ROOT / "qq" / "cosyvoice" / "tmp"


def main() -> int:
    svc = subprocess.Popen([str(PY), str(ROOT / "qq" / "scripts" / "voice_service.py"),
                            "--port", "9883"], cwd=str(ROOT),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, encoding="utf-8", errors="replace", bufsize=1)
    logs: list[str] = []
    threading.Thread(target=lambda: [logs.append(x.rstrip()) for x in svc.stdout],
                     daemon=True).start()
    try:
        deadline = time.time() + 300
        while time.time() < deadline:
            try:
                with urllib.request.urlopen("http://127.0.0.1:9883/health", timeout=5) as r:
                    if json.loads(r.read()).get("ready"):
                        break
            except Exception:  # noqa: BLE001
                time.sleep(3)
        for tag, rvc_on in (("plain", False), ("rvc", True)):
            body = json.dumps({"text": TEXT, "rvc": rvc_on}).encode()
            req = urllib.request.Request("http://127.0.0.1:9883/tts", data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as resp:
                data = resp.read()
            p = OUT / f"step-{tag}.wav"
            p.write_bytes(data)
            i = sf.info(str(p))
            print(f"{tag}: {i.samplerate}Hz {i.duration:.2f}s {len(data) / 1024:.0f}KB")
    finally:
        svc.terminate()
        time.sleep(1)
        print("---- 服务日志 ----")
        for line in logs[-14:]:
            print(line[:160])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
