"""Fix the prompt texts in the verified reference library (ASR output lacks punctuation)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "gsvi" / "ref" / "lib" / "manifest.json"

FIXED = {
    "serious_01.wav": "用双手的起落去掌控乐曲的间距、力度的平衡，将音符转为我想要的声音。",
    "calm_02.wav": "瞧，人是活在安全之下的生物，被恐惧威胁着。",
    "warm_03.wav": "就在这里继续安心等待吧，漫长的等待。",
    "bright_04.wav": "没关系都一样，再靠近一些也好。",
    "question_05.wav": "你将赋予他们什么意义。",
    "serious_06.wav": "小心了，我可能会在任意时刻将指挥棒抛出来。",
}


def main() -> int:
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for item in items:
        if item["file"] in FIXED:
            item["text"] = FIXED[item["file"]]
    MANIFEST.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    for item in items:
        print(item["file"], "|", item["emotion"], "|", item["text"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
