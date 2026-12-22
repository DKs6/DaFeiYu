"""把 qq 根目录散落的调试日志归到 qq/logs/archive/。"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

QQ = Path(__file__).resolve().parent.parent          # DaFeiYu/qq
ARCHIVE = QQ / "logs" / "archive"

PATTERNS = ("*.err", "*.out", "fake_test.log", "install_astrbot.log", "meme_fetch.log",
            "mock_llm.log", "napcat.log", "plugin_test.log", "qqdl.log",
            "bili_pc_launch.log", "edge2.err", "edge_cdp.err", "bili_plain.err",
            "bili_plain.out", "bili_url_test.err")


def main() -> int:
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    moved = 0
    for pat in PATTERNS:
        for f in QQ.glob(pat):
            if not f.is_file():
                continue
            dst = ARCHIVE / f.name
            if dst.exists():
                dst.unlink()
            shutil.move(str(f), str(dst))
            moved += 1
            print("  移动:", f.name)
    print(f"共归置 {moved} 个日志文件 → logs/archive/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
