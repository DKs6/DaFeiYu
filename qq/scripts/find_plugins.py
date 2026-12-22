"""Search the AstrBot plugin market by keyword.

    python scripts/find_plugins.py 表情 语音 b站
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash import call  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(keywords: list[str]) -> int:
    data = call("GET", "/api/v1/plugins/market")
    if data.get("_http_error"):
        print(data)
        return 1
    plugins = {k: v for k, v in (data.get("data") or {}).items() if not k.startswith("$")}
    print(f"market: {len(plugins)} plugins\n")
    for kw in keywords:
        hits = [p for p in plugins.values()
                if kw.lower() in (p.get("name", "") + p.get("display_name", "") + p.get("desc", "")).lower()]
        hits.sort(key=lambda p: -(p.get("stars") or 0))
        print(f"=== {kw} ({len(hits)}) ===")
        for p in hits[:8]:
            print(f"  {p.get('display_name') or p.get('name'):<18} v{p.get('version'):<9} "
                  f"★{p.get('stars', 0):<4} {p.get('name')}")
            print(f"     {(p.get('desc') or '')[:110]}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] or ["表情", "语音", "b站"]))
