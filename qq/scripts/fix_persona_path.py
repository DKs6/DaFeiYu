"""Fix the data_v4.db path depth in the memory plugin."""
from __future__ import annotations

import io
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

P = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "plugins" / "dafeiyu_memory" / "main.py"
OLD = 'db = self.db_path.parents[1] / "data_v4.db"'
NEW = 'db = self.db_path.parents[2] / "data_v4.db"'


def main() -> int:
    s = io.open(P, encoding="utf-8").read()
    n = s.count(OLD)
    s = s.replace(OLD, NEW)
    io.open(P, "w", encoding="utf-8").write(s)
    print(f"replaced {n} occurrence(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
