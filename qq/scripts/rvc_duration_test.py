"""直接用 worker 换声，比较 24k / 32k 输入的时间长度是否被拉长。"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import soundfile as sf

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / "qq" / "rvc" / ".venv310" / "Scripts" / "python.exe"
SRC24 = ROOT / "qq" / "cosyvoice" / "tmp" / "ab-cosy-only.wav"
SRC32 = ROOT / "qq" / "rvc" / "dataset" / "fururu32" / "zh_vo_Chengxiaoshan_main_1_1_410_11.wav"
OUT = ROOT / "qq" / "cosyvoice" / "tmp"


def read_json(stream, timeout=600):
    end = time.time() + timeout
    while time.time() < end:
        line = stream.readline()
        if not line:
            return ""
        if line.strip().startswith("{"):
            return line.strip()
    return ""


def main() -> int:
    p = subprocess.Popen([str(PY), str(ROOT / "qq" / "scripts" / "rvc_worker.py")],
                         cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                         errors="replace", bufsize=1)
    print("ready:", read_json(p.stdout, 240)[:100])
    for tag, src in (("24k", SRC24), ("32k", SRC32)):
        dst = OUT / f"dur-{tag}.wav"
        t0 = time.time()
        p.stdin.write(json.dumps({"in": str(src), "out": str(dst), "pitch": 0}) + "\n")
        p.stdin.flush()
        reply = read_json(p.stdout, 900)
        a = sf.info(str(src))
        if dst.exists():
            b = sf.info(str(dst))
            print(f"{tag}: 输入 {a.samplerate}Hz {a.duration:.2f}s -> 输出 {b.samplerate}Hz "
                  f"{b.duration:.2f}s（{b.duration / a.duration:.2f}x，{time.time() - t0:.1f}s）")
        else:
            print(f"{tag}: 失败 {reply[:200]}")
    p.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
