"""建立 DaFeiYu/self/：人设、日记本、记忆库等「大肥鱼本身」的资料集中存放。

    python qq/scripts/organize_self.py --dry-run
    python qq/scripts/organize_self.py
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

QQ = Path(__file__).resolve().parent.parent            # DaFeiYu/qq
DAFEIYU = QQ.parent
SELF = DAFEIYU / "self"
BILI = DAFEIYU / "bili"

PERSONA = QQ / "persona-dafeiyu.txt"
PERSONA_MIRROR = BILI / "persona-当前人设.txt"
PERSONA_HISTORY = QQ / "persona_history"
NOTES = QQ / "notes"
MEM_DIR = QQ / "astrbot" / "data" / "plugin_data" / "dafeiyu_memory"
MEM_TARGET_DIR = SELF / "memory"

DB_CHAIN = '"astrbot" / "data" / "plugin_data" / "dafeiyu_memory" / "memory.db"'
REPLACEMENTS = [
    # qq 插件（dafeiyu_memory / dafeiyu_bili）
    ('Path(__file__).resolve().parents[5] / "self" / "memory" / "memory.db"',
     'Path(__file__).resolve().parents[5] / "self" / "memory" / "memory.db"'),
    # 人设文件与历史（插件里的常量）
    ('parents[5] / "self" / "persona.md"',
     'parents[5] / "self" / "persona.md"'),
    ('parents[5] / "self" / "persona_history"',
     'parents[5] / "self" / "persona_history"'),
    # 本子目录
    ('NOTES = ROOT.parent / "self" / "notes"', 'NOTES = ROOT.parent / "self" / "notes"'),
    # bili 脚本
    (f'QQ_ROOT / {DB_CHAIN}', 'QQ_ROOT.parent / "self" / "memory" / "memory.db"'),
    # qq 脚本
    (f'ROOT / {DB_CHAIN}', 'ROOT.parent / "self" / "memory" / "memory.db"'),
    (f'Path(__file__).resolve().parent.parent / {DB_CHAIN}',
     'Path(__file__).resolve().parent.parent.parent / "self" / "memory" / "memory.db"'),
]


def patch_file(p: Path, dry: bool) -> bool:
    text = p.read_text(encoding="utf-8")
    new = text
    for old, rep in REPLACEMENTS:
        new = new.replace(old, rep)
    if new == text:
        return False
    if not dry:
        p.write_text(new, encoding="utf-8")
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run

    SELF.mkdir(exist_ok=True)
    (SELF / "persona_history").mkdir(exist_ok=True)
    (SELF / "notes").mkdir(exist_ok=True)
    MEM_TARGET_DIR.mkdir(parents=True, exist_ok=True)

    # 1) 人设：主文件搬到 self，两处留硬链接
    target_persona = SELF / "persona.md"
    print("== 人设")
    if PERSONA.exists() and not target_persona.exists():
        if dry:
            print("  将把 qq/persona-dafeiyu.txt 搬到 self/persona.md")
        else:
            shutil.move(str(PERSONA), str(target_persona))
            print("  搬到 self/persona.md")
    if not dry and target_persona.exists():
        for link in (PERSONA, PERSONA_MIRROR):
            link.parent.mkdir(parents=True, exist_ok=True)
            if link.exists():
                try:
                    if os.path.samefile(link, target_persona):
                        continue
                except OSError:
                    pass
                link.unlink()
            try:
                os.link(target_persona, link)
                print(f"  硬链接 {link.relative_to(DAFEIYU)}")
            except OSError as exc:
                shutil.copy2(target_persona, link)
                print(f"  复制（链接失败 {exc}）{link.relative_to(DAFEIYU)}")

    # 2) 人设历史
    print("== 人设历史")
    if PERSONA_HISTORY.exists() and any(PERSONA_HISTORY.iterdir()):
        for f in PERSONA_HISTORY.glob("*.txt"):
            dst = SELF / "persona_history" / f.name
            if dry:
                continue
            if not dst.exists():
                shutil.move(str(f), str(dst))
        if not dry:
            PERSONA_HISTORY.rmdir()
        print("  已归入 self/persona_history/")

    # 3) 本子（日记 + 笔记）
    print("== 本子")
    if NOTES.exists():
        for f in NOTES.glob("*.md"):
            dst = SELF / "notes" / f.name
            if not dry and not dst.exists():
                shutil.move(str(f), str(dst))
        if not dry:
            try:
                NOTES.rmdir()
            except OSError:
                pass
        print("  已归入 self/notes/")

    # 4) 记忆库
    print("== 记忆库")
    if MEM_DIR.exists():
        for f in MEM_DIR.glob("memory.db*"):
            dst = MEM_TARGET_DIR / f.name
            if dry:
                print("  将移动", f.name)
                continue
            if dst.exists():
                dst.unlink()
            shutil.move(str(f), str(dst))
            print("  移动", f.name)

    # 5) 改代码里的路径
    print("== 改路径")
    targets = list(QQ.glob("scripts/*.py")) + list(BILI.glob("scripts/*.py"))
    targets += list((QQ / "astrbot" / "data" / "plugins").glob("*/main.py"))
    changed = []
    for p in targets:
        try:
            if patch_file(p, dry):
                changed.append(p)
        except Exception as exc:  # noqa: BLE001
            print("  跳过", p.name, exc)
    for p in changed:
        print("  ", p.relative_to(DAFEIYU))
    print(f"共改 {len(changed)} 个文件" + ("（dry-run）" if dry else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
