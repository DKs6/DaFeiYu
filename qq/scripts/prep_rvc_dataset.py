"""把 GPT-SoVITS 的 351 条切片整理成 RVC 训练集（40k 单声道）。

用法：python prep_rvc_dataset.py
输出：
  qq/rvc/dataset/fururu/          ← 40k wav（RVC 训练输入）
  qq/rvc/dataset/fururu_meta.txt  ← 文件名/时长
"""
from __future__ import annotations

import statistics
import sys
from pathlib import Path

import librosa
import soundfile as sf

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]          # DaFeiYu
SRC = ROOT / "qq" / "gsvi" / "GPT-SoVITS-main" / "logs" / "fururu" / "5-wav32k"
OUT = ROOT / "qq" / "rvc" / "dataset" / "fururu"
META = ROOT / "qq" / "rvc" / "dataset" / "fururu_meta.txt"
TARGET_SR = 40000
MIN_SEC, MAX_SEC = 1.0, 11.5


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(SRC.glob("*.wav"))
    if not files:
        print(f"找不到素材：{SRC}")
        return 1
    kept, skipped, total_sec = [], [], 0.0
    for src in files:
        try:
            info = sf.info(str(src))
            if not (MIN_SEC <= info.duration <= MAX_SEC):
                skipped.append((src.name, info.duration))
                continue
            y, _ = librosa.load(str(src), sr=TARGET_SR, mono=True)
            dst = OUT / src.name
            sf.write(str(dst), y, TARGET_SR, subtype="PCM_16")
            kept.append(dst.name)
            total_sec += len(y) / TARGET_SR
        except Exception as exc:  # noqa: BLE001
            skipped.append((src.name, f"ERR {exc}"))
    META.write_text("\n".join(kept), encoding="utf-8")
    print(f"保留 {len(kept)} 条 / 跳过 {len(skipped)} 条")
    print(f"总时长 {total_sec / 60:.1f} 分钟 | 平均 {total_sec / max(1, len(kept)):.2f} 秒")
    if skipped:
        print("跳过的前 5 条:", skipped[:5])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
