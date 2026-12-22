"""Patch build_fururu_refs.py: new sources + JSON-safe manifest."""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "scripts" / "build_fururu_refs.py"

OLD_SRC = '''SOURCES = [
    ("BV1ihbdz6EjH", "抽到弗洛洛的语音（抽取语音）"),
    ("BV1Bi38z8ELT", "抽奖式语音播放"),
    ("BV1ER8YzSEZV", "上船语音+特殊语音"),
    ("BV1V384zRE83", "隐藏语音"),
    ("BV1c8hbz5E6N", "隐藏语音（掉水里）"),
]'''

NEW_SRC = '''SOURCES = [
    ("BV1AdYAzEEmu", "弗洛洛陆战全语音包（提取，较干净）"),
    ("BV1pHK167E7C", "弗洛洛陆战语音包 V2（提取）"),
    ("BV1Bi38z8ELT", "抽奖式语音播放"),
    ("BV1ihbdz6EjH", "抽取语音"),
]'''

OLD_DUMP = '''        manifest.append({k: v for k, v in p.items() if k != "x"} | {"file": name})'''

NEW_DUMP = '''        manifest.append({
            "bvid": p["bvid"], "desc": p["desc"], "start": round(float(p["start"]), 2),
            "secs": round(float(p["secs"]), 2), "rms_db": p["rms_db"],
            "fill_db": p["fill_db"], "score": p["score"], "file": name,
        })'''


def main() -> int:
    s = io.open(P, encoding="utf-8").read()
    for old, new in ((OLD_SRC, NEW_SRC), (OLD_DUMP, NEW_DUMP)):
        if old not in s:
            print("没找到片段:", old.splitlines()[0][:40])
            continue
        s = s.replace(old, new)
        print("替换:", old.splitlines()[0][:40])
    io.open(P, "w", encoding="utf-8").write(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
