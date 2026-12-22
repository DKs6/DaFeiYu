"""Cast manifest numbers to plain floats so json can dump them."""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "scripts" / "build_fururu_refs.py"

OLD = '''            "rms_db": round(rms_db, 1), "fill_db": round(fill_db, 1),
            "score": round(score(rms_db, fill_db, secs), 2), "x": x[s:e],'''
NEW = '''            "rms_db": float(round(rms_db, 1)), "fill_db": float(round(fill_db, 1)),
            "score": float(round(score(rms_db, fill_db, secs), 2)), "x": x[s:e],'''


def main() -> int:
    s = io.open(P, encoding="utf-8").read()
    if OLD not in s:
        print("没找到目标片段")
        return 1
    s = s.replace(OLD, NEW)
    io.open(P, "w", encoding="utf-8").write(s)
    print("已把 rms/fill/score 转成 float")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
