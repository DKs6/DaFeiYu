"""删掉两处兼容用的人设硬链接，把代码统一指向 self/persona.md。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DAFEIYU = Path(__file__).resolve().parent.parent.parent
QQ = DAFEIYU / "qq"
BILI = DAFEIYU / "bili"
SELF_PERSONA = DAFEIYU / "self" / "persona.md"

PLUGIN = QQ / "astrbot" / "data" / "plugins" / "dafeiyu_memory" / "main.py"
CONFIGURE = QQ / "scripts" / "configure_astrbot.py"
RESTORE = QQ / "scripts" / "restore_persona.py"
LINK = QQ / "scripts" / "link_persona.py"


def patch(path: Path, pairs: list[tuple[str, str]]) -> None:
    if not path.exists():
        print("缺文件:", path)
        return
    text = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in text:
            print(f"  {path.name}: 没找到 {old[:44]}")
            continue
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")
    print("已改:", path.name)


def main() -> int:
    # 插件：副本直接指回主文件，sync 自然短路
    patch(PLUGIN, [
        ('PERSONA_MIRROR = Path(__file__).resolve().parents[5] / "bili" / "persona-当前人设.txt"',
         'PERSONA_MIRROR = Path(__file__).resolve().parents[5] / "self" / "persona.md"'),
        ("完整版在 persona-dafeiyu.txt", "完整版在 self/persona.md"),
    ])
    # 入库脚本
    patch(CONFIGURE, [
        ('PERSONA_FILE = ROOT / "persona-dafeiyu.txt"',
         'PERSONA_FILE = ROOT.parent / "self" / "persona.md"'),
    ])
    # 恢复脚本
    patch(RESTORE, [
        ('TARGET = QQ / "persona-dafeiyu.txt"', 'TARGET = ROOT / "self" / "persona.md"'),
        ('MIRROR = ROOT / "bili" / "persona-当前人设.txt"', 'MIRROR = ROOT / "self" / "persona.md"'),
    ])

    # 删除两处硬链接
    for p in (QQ / "persona-dafeiyu.txt", BILI / "persona-当前人设.txt"):
        if p.exists():
            p.unlink()
            print("删除:", p.relative_to(DAFEIYU))
    if LINK.exists():
        LINK.unlink()
        print("删除: qq/scripts/link_persona.py（不再需要）")
    print("self/persona.md 仍在:", SELF_PERSONA.exists(),
          SELF_PERSONA.stat().st_size if SELF_PERSONA.exists() else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
