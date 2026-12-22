"""Extract subtitle lines + timestamps from the PDF the user supplied."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PDF = Path(r"C:\Users\86178\Downloads\bc7a8b4c08e249dbab210144b57c6eb5.pdf")
OUT = ROOT / "cache" / "subs_BV1Js8Tz5EyX.json"

TS = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})")


def main() -> int:
    from pypdf import PdfReader

    reader = PdfReader(str(PDF))
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    print("页数", len(reader.pages), "| 字符", len(text))
    print("--- 前 600 字 ---")
    print(text[:600])

    raw_lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    stamps = [ln for ln in raw_lines if TS.search(ln)][:5]
    print("\n--- 含时间戳的行样例 ---")
    for s in stamps:
        print("  ", s)
    Path(OUT).write_text(json.dumps(raw_lines, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n全部行已存:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
