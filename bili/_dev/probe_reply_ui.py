"""Dump the B站 message-center / reply list to calibrate the reply automation."""
from __future__ import annotations

import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import bili_ui  # noqa: E402


def main() -> int:
    print("serial:", bili_ui.current_serial())
    ok = bili_ui.open_reply_list()
    print("opened reply list:", ok)
    time.sleep(2)
    nodes = bili_ui.dump_nodes()
    print("nodes:", len(nodes))
    for n in nodes:
        text = n["text"] or n["desc"]
        if text:
            print(f"  {n['cls'].split('.')[-1]:12s} {str(n['bounds']):22s} C={int(n['clickable'])} {text[:46]!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
