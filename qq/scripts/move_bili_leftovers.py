"""把 qq/scripts 里其余 import bili_* 的一次性脚本也搬到 bili/scripts/。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

QQ = Path(__file__).resolve().parent.parent
SRC = QQ / "scripts"
DST = QQ.parent / "bili" / "scripts"

ROOT_LINE = re.compile(r'^ROOT = Path\(__file__\)\.resolve\(\)\.parent\.parent.*$', re.M)
KEEP = {"run_gsvi.py", "trim_conversations.py", "configure_astrbot.py", "selfcheck.py",
        "notes.py", "proxy_env.bat", "napcat_run.bat", "move_bili_full.py", "move_bili.py",
        "patch_bili_bats.py", "reorganize_root.py", "tidy_qq_logs.py", "make_launchers.py"}


def main() -> int:
    moved = []
    for p in sorted(SRC.glob("*.py")):
        if p.name in KEEP or p.name.startswith("bili_"):
            continue
        text = p.read_text(encoding="utf-8")
        if not re.search(r"^(import bili_|from bili_)", text, re.M):
            continue
        if "QQ_ROOT =" not in text and ROOT_LINE.search(text):
            text = ROOT_LINE.sub(
                'ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili\n'
                'QQ_ROOT = ROOT.parent / "qq"', text, count=1)
        text = text.replace('ROOT / "astrbot"', 'QQ_ROOT / "astrbot"')
        (DST / p.name).write_text(text, encoding="utf-8")
        p.unlink()
        moved.append(p.name)
    print(f"搬到 bili/scripts 的脚本 {len(moved)} 个：")
    for n in moved:
        print("  ", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
