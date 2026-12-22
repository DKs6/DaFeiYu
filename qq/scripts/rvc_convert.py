"""把一段干声换成弗洛洛的音色（调用 RVC 的离线 CLI）。

用法：
  python qq/scripts/rvc_convert.py 输入.wav 输出.wav [--pitch 0] [--index-rate 0.75]
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
RVC = ROOT / "qq" / "rvc"
REPO = RVC / "repo"
PY = RVC / ".venv310" / "Scripts" / "python.exe"
MODEL = REPO / "assets" / "weights" / "fururu32.pth"


def convert(src: Path, dst: Path, pitch: int = 0, index_rate: float = 0.75,
            model: Path | None = None) -> tuple[bool, str]:
    model = model or MODEL
    if not model.exists():
        return False, f"模型不存在：{model}（训练还没完成？）"
    if not src.exists():
        return False, f"输入不存在：{src}"
    src = src.resolve()
    dst = dst.resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    import os

    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO) + os.pathsep + env.get("PYTHONPATH", "")
    env["PATH"] = str(ROOT / "qq" / "bin") + os.pathsep + env.get("PATH", "")
    cmd = [str(PY), "-m", "infer.cli", "--model", str(model),
           "--input", str(src), "--output", str(dst),
           "--pitch", str(pitch), "--f0-method", "rmvpe",
           "--index-rate", str(index_rate), "--overwrite"]
    proc = subprocess.run(cmd, cwd=str(REPO), env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    ok = proc.returncode == 0 and dst.exists()
    tail = "\n".join((proc.stdout or proc.stderr or "").strip().splitlines()[-6:])
    return ok, tail


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("用法：python rvc_convert.py 输入.wav 输出.wav [--pitch N] [--index-rate R]")
        return 1
    src, dst = Path(argv[0]), Path(argv[1])
    pitch = int(argv[argv.index("--pitch") + 1]) if "--pitch" in argv else 0
    rate = float(argv[argv.index("--index-rate") + 1]) if "--index-rate" in argv else 0.75
    model = Path(argv[argv.index("--model") + 1]) if "--model" in argv else None
    ok, info = convert(src, dst, pitch, rate, model)
    print("成功" if ok else "失败")
    print(info)
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
