"""Find how NapCat parses the -q quick-login argument."""
from __future__ import annotations

import io
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SRC = r"C:\Users\86178\Documents\deepseek-harness\default-workspace\DaFeiYu\qq\napcat\napcat.mjs"


def main() -> int:
    s = io.open(SRC, encoding="utf-8", errors="replace").read()
    for pat in (r'"-q"', r"'-q'", r"-q\b"):
        hits = [m.start() for m in re.finditer(pat, s)]
        print(f"{pat}: {len(hits)} hits")
        for i in hits[:3]:
            snippet = s[max(0, i - 260):i + 260].replace("\n", " ")
            print("   ...", snippet.encode("unicode_escape").decode()[:400])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
