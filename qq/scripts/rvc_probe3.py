"""把 webui 里预处理/特征/训练/建索引的命令行抄出来。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "rvc" / "repo"
WEB = REPO / "webui.py"


def main() -> int:
    text = WEB.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    print("=== get_hparams 定义 ===")
    utils = (REPO / "train" / "utils.py").read_text(encoding="utf-8", errors="replace")
    m = re.search(r"def get_hparams\([\s\S]{0,900}", utils)
    print(m.group(0)[:900] if m else "没找到")
    print("\n=== webui 里的命令 ===")
    for i, line in enumerate(lines, 1):
        if any(k in line for k in ("preprocess.py", "extract_feature", "train_index.py",
                                   "train/train.py", "Preprocess", "Extract")):
            s = line.strip()
            if len(s) > 8:
                print(f"{i:5}: {s[:150]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
