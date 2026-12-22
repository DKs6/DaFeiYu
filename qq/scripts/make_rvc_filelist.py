"""补写 RVC 训练用的 filelist.txt（字段顺序：wav|hubert特征|f0|f0nsf|说话人）。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
EXP_DIR = ROOT / "qq" / "rvc" / "repo" / "logs" / "fururu32"


def main() -> int:
    gt = EXP_DIR / "0_gt_wavs"
    f0 = EXP_DIR / "2a_f0"
    f0nsf = EXP_DIR / "2b-f0nsf"
    feat = EXP_DIR / "3_feature768"
    lines = []
    for wav in sorted(gt.glob("*.wav")):
        stem = wav.stem
        p_f0 = f0 / (wav.name + ".npy")
        p_f0nsf = f0nsf / (wav.name + ".npy")
        p_feat = feat / (stem + ".npy")
        if not (p_f0.exists() and p_f0nsf.exists() and p_feat.exists()):
            continue
        # 单说话人：第 5 列给 0
        lines.append(f"{wav}|{p_feat}|{p_f0}|{p_f0nsf}|0")
    out = EXP_DIR / "filelist.txt"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"写入 {out}：{len(lines)} 行")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
