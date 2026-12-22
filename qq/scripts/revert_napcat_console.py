"""Revert the NapCat network entries that were added for the deleted console."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "napcat" / "config" / "onebot11_1647881238.json"


def main() -> int:
    data = json.loads(CFG.read_text(encoding="utf-8-sig"))
    net = data.get("network") or {}
    removed = []
    for key in ("httpServers", "websocketServers"):
        rows = net.get(key) or []
        kept = [r for r in rows if r.get("name") != "console"]
        if len(kept) != len(rows):
            removed.append(f"{key}: {len(rows) - len(kept)} 条")
        net[key] = kept
    data["network"] = net
    CFG.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("已移除：", "，".join(removed) or "没有需要移除的")
    print("httpServers:", net.get("httpServers"))
    print("websocketServers:", net.get("websocketServers"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
