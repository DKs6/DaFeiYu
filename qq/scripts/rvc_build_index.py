"""给 RVC 建 faiss 索引（用已提取的 3_feature768）。"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
RVC = ROOT / "qq" / "rvc"
REPO = RVC / "repo"
PY = RVC / ".venv310" / "Scripts" / "python.exe"
EXP_DIR = REPO / "logs" / "fururu32"


def main() -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO) + os.pathsep + env.get("PYTHONPATH", "")
    env["PATH"] = str(ROOT / "qq" / "bin") + os.pathsep + env.get("PATH", "")
    cmd = [str(PY), "-m", "train.train_index", EXP_DIR.name, "v2",
           str(REPO / "assets" / "indices"), "4", "single"]
    proc = subprocess.run(cmd, cwd=str(REPO), env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    out = (proc.stdout or "") + (proc.stderr or "")
    print("\n".join(out.strip().splitlines()[-10:]))
    idx = list((REPO / "assets" / "indices").glob("*.index")) if (REPO / "assets" / "indices").exists() else []
    print("索引文件:", [p.name for p in idx] or "（未生成）")
    return 0 if proc.returncode == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
