"""打印 webui 里 预处理 / 特征提取 / 建索引 的完整命令与上下文。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "rvc" / "repo"
WEB = REPO / "webui.py"


def main() -> int:
    lines = WEB.read_text(encoding="utf-8", errors="replace").splitlines()
    for i, line in enumerate(lines, 1):
        low = line.lower()
        if any(k in low for k in ("extract", "train_index.py", "preprocess.py")):
            s = line.strip()
            if len(s) > 6:
                print(f"{i:5}: {s[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
