"""本地笔记：她每天看到的东西、学到的东西、本来想说的话，全写进 markdown。

只读模式下不碰 B站 的写接口，但日子照过——
`qq/notes/2026-10-23.md` 就是她这一天的本子。

    python scripts/notes.py            # 看今天的
    python scripts/notes.py --list     # 有哪些天的
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
NOTES = ROOT.parent / "self" / "notes"


def note_path(day: str | None = None) -> Path:
    return NOTES / f"{day or time.strftime('%Y-%m-%d')}.md"


def diary_path(day: str | None = None) -> Path:
    return NOTES / "diary" / f"{day or time.strftime('%Y-%m-%d')}.md"


def append_diary(text: str, day: str | None = None) -> Path:
    """日记单独存：self/notes/diary/YYYY-MM-DD.md（同一天重写，不追加）。"""
    path = diary_path(day)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")
    return path


def append(text: str, day: str | None = None) -> Path:
    path = note_path(day)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", encoding="utf-8") as fh:
        if new:
            fh.write(f"# {day or time.strftime('%Y-%m-%d')} 的本子\n\n")
        fh.write(text.rstrip() + "\n")
    return path


def read(day: str | None = None) -> str:
    path = note_path(day)
    try:
        return path.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return ""


def list_notes(limit: int = 7) -> list[str]:
    if not NOTES.exists():
        return []
    return sorted((p.stem for p in NOTES.glob("*.md")), reverse=True)[:limit]


def main(argv: list[str]) -> int:
    if "--list" in argv:
        for d in list_notes(14):
            print(d)
        return 0
    text = read(argv[0] if argv else None)
    print(text[:3000] if text else "（今天还没写）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
