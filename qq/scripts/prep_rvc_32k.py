"""准备 32k 数据集（直接用 GPT-SoVITS 的 32k 切片，保持原始采样率）。"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import soundfile as sf

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "qq" / "gsvi" / "GPT-SoVITS-main" / "logs" / "fururu" / "5-wav32k"
DST = ROOT / "qq" / "rvc" / "dataset" / "fururu32"
MIN_SEC, MAX_SEC = 1.0, 11.5


def main() -> int:
    DST.mkdir(parents=True, exist_ok=True)
    kept = 0
    for src in sorted(SRC.glob("*.wav")):
        info = sf.info(str(src))
        if not (MIN_SEC <= info.duration <= MAX_SEC):
            continue
        shutil.copy2(src, DST / src.name)
        kept += 1
    print(f"32k 数据集就绪：{kept} 条 → {DST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
