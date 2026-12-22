"""Proofread sheet from SenseVoice results (emotion tags kept as a hint)."""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
JSONL = ROOT / "cache" / "game_voice_sv.jsonl"
OUT_MD = ROOT / "docs" / "game-voice-proofread.md"
OUT_CSV = ROOT / "docs" / "game-voice-proofread.csv"


def main() -> int:
    rows = []
    for line in JSONL.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        rows.append(r)
    rows.sort(key=lambda r: r["file"])
    ok = [r for r in rows if len(re.sub(r"[^\u4e00-\u9fa5]", "", r.get("asr") or "")) >= 2]
    print(f"总 {len(rows)} 条 | 有文本 {len(ok)} | 总时长 {sum(r['secs'] for r in ok)/60:.1f} 分钟")
    print("语气标签分布:", dict(Counter(r.get("emotion") or "?" for r in rows)))

    md = ["# 游戏语音校对表（SenseVoice 转写）", "",
          f"共 {len(rows)} 条，总时长 {sum(r['secs'] for r in ok)/60:.1f} 分钟。", "",
          "**怎么填**：只改最后一列「正确文本」；整句都对就写 `ok`；识别崩了写 `bad`。", "",
          "| # | 文件 | 时长 | 语气 | 识别 | 正确文本 |", "|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        md.append(f"| {i} | {r['file']} | {r['secs']}s | {r.get('emotion','')} | "
                  f"{(r.get('asr') or '')[:52]} |  |")
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")

    csv = ["file,secs,emotion,asr,correct"]
    for r in rows:
        csv.append(f'"{r["file"]}",{r["secs"]},{r.get("emotion","")},"{(r.get("asr") or "").replace(chr(34), chr(39))}",""')
    OUT_CSV.write_text("\n".join(csv) + "\n", encoding="utf-8")
    print(f"已写 {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
