"""验证语气记录链路：写一条 tone_log → 记忆插件读到 → 日报统计到。"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "self" / "memory" / "memory.db"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    voice = load(ROOT / "qq" / "astrbot" / "data" / "plugins" / "dafeiyu_voice" / "main.py",
                 "vplug")
    voice.log_tone("sarcastic", "哦，那你可真厉害（测试）")
    with sqlite3.connect(DB) as conn:
        row = conn.execute("SELECT tone, text FROM tone_log ORDER BY id DESC LIMIT 1").fetchone()
    print("写入:", row)

    mem = load(ROOT / "qq" / "astrbot" / "data" / "plugins" / "dafeiyu_memory" / "main.py",
               "mplug")
    m = mem.Memory
    mem_obj = object.__new__(m)
    mem_obj.db_path = DB
    print("记忆插件最近语气:", m._recent_tone(mem_obj, 5))

    bili = load(ROOT / "qq" / "astrbot" / "data" / "plugins" / "dafeiyu_bili" / "main.py",
                "bplug")
    b = bili.BiliWatcher
    bili_obj = object.__new__(b)
    today = time.strftime("%Y-%m-%d")
    print("日报语气统计:", b._tone_of_day(bili_obj, today))
    with sqlite3.connect(DB) as conn:
        conn.execute("DELETE FROM tone_log WHERE text LIKE '%（测试）%'")
    print("测试数据已清理")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
