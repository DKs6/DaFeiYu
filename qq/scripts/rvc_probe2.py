"""查清 RVC 训练入口是怎么被调用的。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "rvc" / "repo"


def show(path: Path, needles: tuple[str, ...], limit: int = 6) -> None:
    if not path.exists():
        print(f"[缺失] {path}")
        return
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    print(f"\n=== {path.relative_to(REPO)}（{len(lines)} 行）===")
    for i, line in enumerate(lines, 1):
        if any(n in line for n in needles):
            print(f"{i:4}: {line.strip()[:110]}")
            limit -= 1
            if limit <= 0:
                break


def main() -> int:
    show(REPO / "train" / "train.py", ("argv", "environ", "get_hparams", "argparse", "__main__"))
    show(REPO / "webui.py", ("train", "subprocess", "Popen", "run_script"), limit=10)
    for p in REPO.glob("*.py"):
        show(p, ("train.py", "train/train"), limit=3)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
