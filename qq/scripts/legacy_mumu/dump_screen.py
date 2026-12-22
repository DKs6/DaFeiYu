"""Dump the current screen nodes (compact) for 720p debugging."""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import bili_ui  # noqa: E402


def main() -> int:
    nodes = bili_ui.dump_nodes()
    print("nodes:", len(nodes))
    for n in nodes:
        text = n["desc"] or n["text"]
        if not text:
            continue
        print(f"  {n['cls'].split('.')[-1]:12s} {str(n['bounds']):24s} {text[:46]!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
