"""Dump the comment area + input bar of the current B站 page."""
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
        text = n["text"] or n["desc"]
        if not text:
            continue
        y = n["bounds"][1]
        tag = "EDIT" if n["cls"].endswith("EditText") else "    "
        if y > 1400 or tag == "EDIT":
            print(f"  {tag} {n['cls'].split('.')[-1]:12s} {str(n['bounds']):22s} {text[:46]!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
