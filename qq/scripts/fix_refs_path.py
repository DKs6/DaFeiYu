"""GSVI 已删除：把代码里的参考库路径改到 qq/voice_refs。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
FILES = [
    "qq/scripts/voice_service.py",
    "qq/scripts/set_voice_ref.py",
    "qq/scripts/cosyvoice_tts.py",
    "qq/scripts/make_clean_ref.py",
    "qq/scripts/ref_rank.py",
    "qq/scripts/ref_onset_probe.py",
    "qq/scripts/ref_speech_score.py",
    "qq/scripts/cv2_files.py",
    "qq/astrbot/data/plugins/dafeiyu_voice/main.py",
]
PAIRS = [
    ('ROOT / "qq" / "gsvi" / "ref"', 'ROOT / "qq" / "voice_refs"'),
    ("qq\\gsvi\\ref", "qq\\voice_refs"),
    ("qq/gsvi/ref", "qq/voice_refs"),
]


def main(argv: list[str]) -> int:
    for rel in FILES:
        p = ROOT / rel
        if not p.exists():
            print("跳过（不存在）", rel)
            continue
        text = p.read_text(encoding="utf-8")
        before = text
        for old, new in PAIRS:
            text = text.replace(old, new)
        if text != before:
            p.write_text(text, encoding="utf-8")
            print("已改", rel)
        else:
            print("无变化", rel)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
