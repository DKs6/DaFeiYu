"""起服务、发一次 /tts、把服务日志和错误都打出来。"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / "qq" / "rvc" / ".venv310" / "Scripts" / "python.exe"
SVC = ROOT / "qq" / "scripts" / "voice_service.py"


def main() -> int:
    proc = subprocess.Popen([str(PY), str(SVC), "--port", "9882"], cwd=str(ROOT),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", bufsize=1)
    logs: list[str] = []

    def pump() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            logs.append(line.rstrip())

    threading.Thread(target=pump, daemon=True).start()
    try:
        deadline = time.time() + 240
        while time.time() < deadline:
            try:
                with urllib.request.urlopen("http://127.0.0.1:9882/health", timeout=5) as r:
                    if json.loads(r.read()).get("ready"):
                        print("就绪")
                        break
            except Exception:  # noqa: BLE001
                time.sleep(3)
        req = urllib.request.Request(
            "http://127.0.0.1:9882/tts",
            data=json.dumps({"text": "你好呀，今天过得怎么样？", "rvc": True}).encode(),
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=400) as r:
                body = r.read()
                print("HTTP", r.status, f"{len(body) / 1024:.0f}KB")
                (ROOT / "qq" / "cosyvoice" / "tmp" / "dbg-out.wav").write_bytes(body)
        except urllib.error.HTTPError as exc:
            print("HTTP", exc.code, exc.read()[:400])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:  # noqa: BLE001
            proc.kill()
        print("---- 服务日志 ----")
        for line in logs[-25:]:
            print(line[:200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
