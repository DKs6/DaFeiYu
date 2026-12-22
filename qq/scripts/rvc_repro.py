"""复现 worker 的换声失败：把 stdout/stderr 分开，抓到完整信息。"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / "qq" / "rvc" / ".venv310" / "Scripts" / "python.exe"


def read_json_line(stream, timeout_s: float = 120) -> str:
    end = time.time() + timeout_s
    while time.time() < end:
        line = stream.readline()
        if not line:
            return ""
        line = line.strip()
        if line.startswith("{"):
            return line
    return ""


def main() -> int:
    src = ROOT / "qq" / "cosyvoice" / "tmp" / "cv-test.wav"
    dst = ROOT / "qq" / "cosyvoice" / "tmp" / "worker-repro.wav"
    p = subprocess.Popen([str(PY), str(ROOT / "qq" / "scripts" / "rvc_worker.py")],
                         cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, encoding="utf-8",
                         errors="replace", bufsize=1)
    ready = read_json_line(p.stdout, 180)
    print("ready:", ready[:120])
    if not ready:
        print("起不来，stderr:")
        print((p.stderr.read() if p.stderr else "")[-2000:])
        p.kill()
        return 1
    t0 = time.time()
    p.stdin.write(json.dumps({"in": str(src), "out": str(dst), "pitch": 0}) + "\n")
    p.stdin.flush()
    reply = read_json_line(p.stdout, 600)
    print(f"结果（{time.time() - t0:.1f}s）:", reply[:2200])
    if not reply:
        print("worker 死了，stderr:")
        print((p.stderr.read() if p.stderr else "")[-2500:])
    p.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
