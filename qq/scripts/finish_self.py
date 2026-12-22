"""收尾 self/ 整理：搬 diary、修 bili 插件实现里的记忆库路径、校验数据库。"""
from __future__ import annotations

import shutil
import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DAFEIYU = Path(__file__).resolve().parent.parent.parent      # DaFeiYu
QQ = DAFEIYU / "qq"
SELF = DAFEIYU / "self"
BILI_PLUGIN = DAFEIYU / "bili" / "plugin" / "bili_plugin.py"

OLD = 'Path(get_astrbot_data_path()) / "plugin_data" / "dafeiyu_memory" / "memory.db"'
NEW = 'Path(__file__).resolve().parents[1] / "self" / "memory" / "memory.db"'


def main() -> int:
    # 1) diary
    diary_src = QQ / "notes" / "diary"
    if diary_src.exists():
        dst = SELF / "notes" / "diary"
        dst.mkdir(parents=True, exist_ok=True)
        for f in diary_src.glob("*.md"):
            target = dst / f.name
            if not target.exists():
                shutil.move(str(f), str(target))
        shutil.rmtree(diary_src, ignore_errors=True)
        print("diary 已归入 self/notes/diary/")
    if (QQ / "notes").exists():
        shutil.rmtree(QQ / "notes", ignore_errors=True)
        print("qq/notes 已删除")

    # 2) bili 插件实现
    if BILI_PLUGIN.exists():
        text = BILI_PLUGIN.read_text(encoding="utf-8")
        if OLD in text:
            BILI_PLUGIN.write_text(text.replace(OLD, NEW), encoding="utf-8")
            print("bili/plugin/bili_plugin.py 记忆库路径已改")
        else:
            print("bili 插件里没找到旧路径（可能已经改过）")

    # 3) 校验数据库
    db = SELF / "memory" / "memory.db"
    con = sqlite3.connect(db)
    tabs = [r[0] for r in con.execute(
        "select name from sqlite_master where type='table'")]
    print(f"memory.db 表 {len(tabs)} 个")
    for t in tabs:
        n = con.execute(f"select count(*) from {t}").fetchone()[0]
        print(f"  {t}: {n} 行")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
