"""Inspect AstrBot agent/context settings that affect request body size."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CFG = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "cmd_config.json"


def main() -> int:
    c = json.loads(CFG.read_text(encoding="utf-8-sig"))
    for key in ("agent_runner", "provider_settings", "provider_ltm_settings"):
        print(f"\n===== {key} =====")
        print(json.dumps(c.get(key), ensure_ascii=False, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
