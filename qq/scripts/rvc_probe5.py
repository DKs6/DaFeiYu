"""列出 RVC 各训练脚本自己的命令行参数，拼出可用的训练流水线。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "rvc" / "repo"

FILES = [
    "train/preprocess.py",
    "train/dataset/extract_f0.py",
    "train/dataset/extract_hubert_feature.py",
    "train/train.py",
    "train/train_index.py",
]


def main() -> int:
    for rel in FILES:
        p = REPO / rel
        if not p.exists():
            print(f"[缺失] {rel}")
            continue
        src = p.read_text(encoding="utf-8", errors="replace")
        args = re.findall(r"add_argument\(\s*[\"']([^\"']+)", src)
        print(f"\n=== {rel}（{len(src.splitlines())} 行）参数 {len(args)} ===")
        print("  " + " ".join(args))
        m = re.search(r"def get_hparams\([\s\S]{0,200}", src)
        if m:
            print("  get_hparams:", m.group(0).splitlines()[0])
        for i, line in enumerate(src.splitlines(), 1):
            if "__main__" in line or "sys.argv" in line:
                print(f"  {i}: {line.strip()[:100]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
