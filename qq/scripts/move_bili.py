"""把 B站 功能整体搬到 DaFeiYu/bili/，并改写相关脚本里的路径。

    python qq/scripts/move_bili.py --dry-run
    python qq/scripts/move_bili.py
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

QQ = Path(__file__).resolve().parent.parent          # DaFeiYu/qq
BILI = QQ.parent / "bili"                            # DaFeiYu/bili
SCRIPTS_SRC = QQ / "scripts"
SCRIPTS_DST = BILI / "scripts"

MOVE_FILES = ["bili_stickers.json", "bili_stickers_gif.json", "bili_tab.json"]
MOVE_DIRS = ["bili_profile", "stickers_static"]

# 脚本里需要从 bili 根指回 qq 根的路径
QQ_PATHS = [
    ('ROOT / "astrbot"', 'QQ_ROOT / "astrbot"'),
]


def script_names() -> list[str]:
    return sorted(p.name for p in SCRIPTS_SRC.glob("bili_*.py"))


def patch_script_text(name: str, text: str) -> str:
    # 所有脚本统一补一个 QQ_ROOT
    if "QQ_ROOT =" not in text:
        text = re.sub(
            r'^ROOT = Path\(__file__\)\.resolve\(\)\.parent\.parent$',
            'ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili\n'
            'QQ_ROOT = ROOT.parent / "qq"',
            text, count=1, flags=re.M)
    for old, new in QQ_PATHS:
        text = text.replace(old, new)
    # 插件仓库在 qq 下
    text = text.replace('ROOT / "astrbot" / "data" / "plugin_data"',
                        'QQ_ROOT / "astrbot" / "data" / "plugin_data"')
    return text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    BILI.mkdir(exist_ok=True)
    SCRIPTS_DST.mkdir(exist_ok=True)
    (BILI / "plugin").mkdir(exist_ok=True)

    names = script_names()
    print(f"要搬的脚本 {len(names)} 个：" + "、".join(names))
    for name in names:
        src = SCRIPTS_SRC / name
        text = src.read_text(encoding="utf-8")
        new_text = patch_script_text(name, text)
        if args.dry_run:
            changed = new_text != text
            print(f"  {name}: {'需要改路径' if changed else '路径无需改'}")
            continue
        (SCRIPTS_DST / name).write_text(new_text, encoding="utf-8")
        src.unlink()
        print(f"  搬走 {name}")

    for name in MOVE_FILES + MOVE_DIRS:
        src = QQ / name
        dst = BILI / name
        if not src.exists():
            print(f"  跳过（不存在） {name}")
            continue
        if args.dry_run:
            print(f"  将移动 {name}")
            continue
        if dst.exists():
            print(f"  目标已存在，跳过 {name}")
            continue
        shutil.move(str(src), str(dst))
        print(f"  移动 {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
