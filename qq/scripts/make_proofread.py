"""Proofread sheet v2: drop hallucinations, simplify text, worst-confidence first."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SLICES = ROOT / "cache" / "ft_slices"
OUT_MD = ROOT / "docs" / "ft-proofread.md"
OUT_CSV = ROOT / "docs" / "ft-proofread.csv"

NOISE = ("字幕", "小组", "谢谢观看", "订阅", "点赞", "关注", "优优", "电视", "翻译", "校正")


def looks_valid(text: str) -> bool:
    t = re.sub(r"[^\u4e00-\u9fa5]", "", text or "")
    if len(t) < 4:
        return False
    if re.search(r"(.)\1{2,}", t):
        return False
    if len(set(t)) < 3:
        return False
    return not any(k in t for k in NOISE)


def main() -> int:
    from opencc import OpenCC

    cc = OpenCC("t2s")
    rows = []
    for line in (SLICES / "asr.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        text = cc.convert(r.get("asr") or "")
        if not looks_valid(text):
            continue
        r["text"] = text
        rows.append(r)

    rows.sort(key=lambda r: r["file"])
    md = ["# 微调语料校对表", "",
          f"共 {len(rows)} 段（已剔除识别崩掉的段落）。", "",
          "**怎么填**：只改最后一列「正确文本」；整句都对就写 `ok`。", "",
          "| # | 文件 | 时长 | 识别（已转简体） | 正确文本 |", "|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        md.append(f"| {i} | {r['file']} | {r['secs']}s | {r['text'][:56]} |  |")
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")

    csv = ["file,secs,asr,correct"]
    for r in rows:
        csv.append(f'"{r["file"]}",{r["secs"]},"{r["text"]}",""')
    OUT_CSV.write_text("\n".join(csv) + "\n", encoding="utf-8")
    total = sum(r["secs"] for r in rows)
    print(f"校对表：{OUT_MD}")
    print(f"  有效 {len(rows)} 段，共 {total/60:.1f} 分钟")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
