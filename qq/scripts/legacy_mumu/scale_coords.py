"""Scale hardcoded design coordinates in bili_ui to the current screen resolution."""
from __future__ import annotations

import io
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "scripts" / "bili_ui.py"

REPLACEMENTS = [
    ("tap(1011, 138)", "tap_design(1011, 138)"),
    ("tap(400, 1790)", "tap_design(400, 1790)"),
    ("tap(300, 1854)", "tap_design(300, 1854)"),
    ("tap(540, 1848)", "tap_design(540, 1848)"),
    ("tap(960, 1809)", "tap_design(960, 1809)"),
    ('shell("input swipe 540 1500 540 900 300")', "swipe_design(540, 1500, 540, 900)"),
]


def main() -> int:
    s = io.open(P, encoding="utf-8").read()
    for old, new in REPLACEMENTS:
        n = s.count(old)
        if n:
            s = s.replace(old, new)
            print(f"{n}x {old} -> {new}")
    # 导入 tap_design / swipe_design
    if "tap_design" in s and "tap_design" not in s.split("from phone import")[1].split("\n")[0]:
        s = s.replace(
            "from phone import CONNECT, SERIAL, _run, adb, current_serial, dump_nodes, shell, tap, type_text",
            "from phone import (CONNECT, SERIAL, _run, adb, current_serial, dump_nodes, shell, swipe_design,\n                   tap, tap_design, type_text)",
        )
        print("imports updated")
    io.open(P, "w", encoding="utf-8").write(s)
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
