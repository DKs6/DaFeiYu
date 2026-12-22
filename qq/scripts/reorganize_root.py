"""整理 DaFeiYu 目录：删除桌宠相关，把旧 Python 版归档到 legacy/，建立 bili/ 说明。"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent.parent   # DaFeiYu
LEGACY = ROOT / "legacy"
BILI = ROOT / "bili"

MOVE_TO_LEGACY = [
    "dafeiyu", "tests", "data", "docs",
    "run.py", "env.ps1", "config.example.json", "README.md",
    "启动B站.bat", "启动控制台.bat", "跑自检.bat",
]
DELETE = ["pet", "shots", ".dotnet", ".nuget",
          "启动桌宠.bat", "构建桌宠.bat", "tools", "debug.log"]


def main() -> int:
    LEGACY.mkdir(exist_ok=True)
    BILI.mkdir(exist_ok=True)

    print("== 归档到 legacy/")
    for name in MOVE_TO_LEGACY:
        src = ROOT / name
        if not src.exists():
            print("  跳过（不存在）:", name)
            continue
        dst = LEGACY / name
        if dst.exists():
            print("  目标已存在，跳过:", name)
            continue
        shutil.move(str(src), str(dst))
        print("  移动:", name)

    print("\n== 删除桌宠相关")
    removed = 0
    for name in DELETE:
        src = ROOT / name
        if not src.exists():
            print("  跳过（不存在）:", name)
            continue
        if src.is_dir():
            shutil.rmtree(src, ignore_errors=True)
        else:
            src.unlink(missing_ok=True)
        removed += 1
        print("  删除:", name)
    print(f"  共删除 {removed} 项")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
