"""Open the reply/@ list and dump what's on it (calibration for the reply flow)."""
from __future__ import annotations

import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import bili_ui  # noqa: E402


def main() -> int:
    print("open_reply_list:", bili_ui.open_reply_list())
    time.sleep(2)
    nodes = bili_ui.dump_nodes()
    print("nodes:", len(nodes))
    shown = 0
    for n in nodes:
        text = n["desc"] or n["text"]
        if not text:
            continue
        print(f"  {n['cls'].split('.')[-1]:12s} {str(n['bounds']):22s} C={int(n['clickable'])} {text[:50]!r}")
        shown += 1
        if shown >= 30:
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
