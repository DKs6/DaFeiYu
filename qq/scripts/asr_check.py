"""用 FunASR 转写一段音频，用于检查有没有多字/漏字。"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
ASR_PY = ROOT / "qq" / "gsvi" / ".venv" / "Scripts" / "python.exe"
CACHE = ROOT / "qq" / "cosyvoice" / ".modelscope"


def transcribe(path: Path) -> str:
    CACHE.mkdir(parents=True, exist_ok=True)
    code = f"""
import warnings
warnings.filterwarnings("ignore")
from funasr import AutoModel
m = AutoModel(model="iic/SenseVoiceSmall", disable_update=True, device="cpu")
r = m.generate(input=r"{path}", language="zh", use_itn=True)
print("TEXT:" + r[0]["text"])
"""
    env = dict(os.environ)
    env["HOME"] = str(ROOT)
    env["USERPROFILE"] = str(ROOT)
    env["MODELSCOPE_CACHE"] = str(CACHE)
    env["MODELSCOPE_HOME"] = str(CACHE)
    proc = subprocess.run([str(ASR_PY), "-c", code], capture_output=True, text=True,
                          env=env, encoding="utf-8", errors="replace", timeout=1200)
    for line in (proc.stdout or "").splitlines():
        if line.startswith("TEXT:"):
            return line[5:]
    return "<ASR 失败> " + (proc.stderr or "")[-300:]


def main(argv: list[str]) -> int:
    if not argv:
        print("用法: python asr_check.py 音频.wav [...]")
        return 1
    for name in argv:
        print(name, "->", transcribe(Path(name)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
