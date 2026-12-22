"""从 persona_history 恢复人设文件（修复编码被破坏的情况）。"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent.parent     # DaFeiYu
QQ = ROOT / "qq"
TARGET = ROOT / "self" / "persona.md"
MIRROR = ROOT / "self" / "persona.md"
HISTORY = QQ / "persona_history"


def show(path: Path) -> tuple[int, str]:
    t = path.read_text(encoding="utf-8", errors="replace")
    return len(t), t


def main() -> int:
    files = sorted(HISTORY.glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        print("没有历史版本")
        return 1
    best = None
    for f in files:
        n, t = show(f)
        if 2500 <= n <= 4500 and "大肥鱼" in t and "�" not in t:
            best = (f, n, t)
            break
    if not best:
        print("历史版本里也没有合适的")
        for f in files[:5]:
            n, _ = show(f)
            print(f"  {f.name}: {n} 字")
        return 1

    f, n, text = best
    print(f"用 {f.name}（{n} 字）恢复")
    TARGET.write_text(text, encoding="utf-8")
    print("写回", TARGET.name, "→", TARGET.stat().st_size, "bytes")

    if MIRROR.exists():
        MIRROR.write_text(text, encoding="utf-8")
        print("同步", MIRROR.name, "→", MIRROR.stat().st_size, "bytes")

    db = QQ / "astrbot" / "data" / "data_v4.db"
    try:
        with sqlite3.connect(db, timeout=10) as conn:
            conn.execute("UPDATE personas SET system_prompt=? WHERE persona_id=?",
                         (text, "dafeiyu"))
        print("数据库 personas 已同步")
    except Exception as exc:  # noqa: BLE001
        print("数据库同步失败:", exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
