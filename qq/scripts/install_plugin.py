"""Install a plugin from the AstrBot market by id.

    python scripts/install_plugin.py meme_manager
    python scripts/install_plugin.py astrbot_plugin_parser
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash import call  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(plugin_id: str) -> int:
    market = call("GET", "/api/v1/plugins/market")
    data = market.get("data") or {}
    key = plugin_id if plugin_id in data else None
    entry = data.get(key) if key else None
    if not entry:
        key = next((k for k, v in data.items()
                    if isinstance(v, dict) and v.get("name") == plugin_id), None)
        entry = data.get(key) if key else None
    if not entry:
        hits = [k for k in data if plugin_id in k]
        print(f"not found: {plugin_id}; similar: {hits[:10]}")
        return 1
    print(f"installing {entry.get('display_name')} v{entry.get('version')} "
          f"({entry.get('name')})")
    payload = {
        "url": entry.get("repo") or entry.get("download_url"),
        "download_url": entry.get("download_url"),
        "market_plugin_id": key,
        "install_method": "market",
        "ignore_version_check": False,
    }
    res = call("POST", "/api/v1/plugins/install/url", payload)
    print(json.dumps(res, ensure_ascii=False)[:1200])
    return 0 if res.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
