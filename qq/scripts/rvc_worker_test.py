"""直接测 RVC worker：GPU / CPU 两种模式各跑一次，打印它自己的报错。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / "qq" / "rvc" / ".venv310" / "Scripts" / "python.exe"
WORKER = ROOT / "qq" / "scripts" / "rvc_worker.py"
SRC = ROOT / "qq" / "cosyvoice" / "tmp" / "cv-test.wav"


def run(cpu: bool) -> None:
    env = dict(os.environ)
    if cpu:
        env["CUDA_VISIBLE_DEVICES"] = ""
    dst = ROOT / "qq" / "cosyvoice" / "tmp" / f"worker-{'cpu' if cpu else 'gpu'}.wav"
    t0 = time.time()
    p = subprocess.Popen([str(PY), str(WORKER)], cwd=str(ROOT), env=env,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, encoding="utf-8",
                         errors="replace", bufsize=1)
    try:
        ready = p.stdout.readline() if p.stdout else ""
        print(("CPU" if cpu else "GPU"), "ready:", ready.strip()[:150])
        assert p.stdin and p.stdout
        p.stdin.write(json.dumps({"in": str(SRC), "out": str(dst), "pitch": 0}) + "\n")
        p.stdin.flush()
        line = p.stdout.readline()
        print("结果:", line.strip()[:300], f"| {time.time() - t0:.1f}s")
    finally:
        p.terminate()
        try:
            err = p.stderr.read() if p.stderr else ""
        except Exception:  # noqa: BLE001
            err = ""
        if err.strip():
            print("stderr 尾部:", err.strip()[-400:])


def main() -> int:
    run(False)
    run(True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
