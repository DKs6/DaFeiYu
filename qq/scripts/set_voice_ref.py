"""把语音服务的参考音频换成“提示文本较短”的那条（避免短句被警告）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
SVC = ROOT / "qq" / "scripts" / "voice_service.py"
MANIFEST = ROOT / "qq" / "voice_refs" / "lib" / "manifest.json"
TARGET = "sub_16.wav"


def main(argv: list[str]) -> int:
    target = argv[0] if argv else TARGET
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    item = next(x for x in items if x["file"] == target)
    text = item["text"]
    src = SVC.read_text(encoding="utf-8")
    old_ref_line = [ln for ln in src.splitlines() if ln.startswith("REF =")][0]
    new_ref = 'REF = ROOT / "qq" / "voice_refs" / "lib" / "%s"' % target
    old_text_line = [ln for ln in src.splitlines() if ln.startswith("REF_TEXT =")][0]
    new_text_line = "REF_TEXT = %s" % json.dumps(text, ensure_ascii=False)
    src = src.replace(old_ref_line, new_ref).replace(old_text_line, new_text_line)
    SVC.write_text(src, encoding="utf-8")
    print("参考:", target, "| 时长", item["duration"], "| 字", len(text))
    print("已更新", SVC.name)
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))
