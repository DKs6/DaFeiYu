"""Build the proofreading sheet for the game-voice ASR results."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
JSONL = ROOT / "cache" / "game_voice_asr.jsonl"
OUT_MD = ROOT / "docs" / "game-voice-proofread.md"
OUT_CSV = ROOT / "docs" / "game-voice-proofread.csv"
NOISE = ("字幕", "小组", "谢谢观看", "订阅", "点赞", "关注", "翻译", "校正")


def looks_valid(text: str) -> bool:
    t = re.sub(r"[^\u4e00-\u9fa5]", "", text or "")
    if len(t) < 3:
        return False
    if re.search(r"(.)\1{3,}", t):
        return False
    return not any(k in t for k in NOISE)


def main() -> int:
    from opencc import OpenCC

    cc = OpenCC("t2s")
    rows = []
    for line in JSONL.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        text = cc.convert(r.get("asr") or "")
        r["text"] = text
        r["ok"] = looks_valid(text)
        rows.append(r)
    rows.sort(key=lambda r: r["file"])

    valid = [r for r in rows if r["ok"]]
    md = ["# 游戏语音校对表", "",
          f"共 {len(rows)} 条，其中 {len(valid)} 条识别出有效文本、{len(rows)-len(valid)} 条可能识别失败。", "",
          "**怎么填**：只改最后一列「正确文本」；整句都对就写 `ok`，识别失败的写 `bad`（会直接丢弃）。", "",
          "| # | 文件 | 时长 | 识别（简体） | 正确文本 |", "|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        md.append(f"| {i} | {r['file']} | {r['secs']}s | {r['text'][:56]} |  |")
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")

    csv = ["file,secs,asr,correct"]
    for r in rows:
        csv.append(f'"{r["file"]}",{r["secs"]},"{r["text"]}",""')
    OUT_CSV.write_text("\n".join(csv) + "\n", encoding="utf-8")
    total = sum(r["secs"] for r in valid)
    print(f"{OUT_MD}")
    print(f"  总 {len(rows)} 条 | 有效 {len(valid)} 条（{total/60:.1f} 分钟）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
