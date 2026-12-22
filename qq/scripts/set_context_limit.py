"""Bound the chat context window so requests never exceed the provider body limit."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CFG = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "cmd_config.json"
MAX_TURNS = 30


def main() -> int:
    cfg = json.loads(CFG.read_text(encoding="utf-8-sig"))
    comp = cfg.setdefault("agent_runner", {}).setdefault("config", {}).setdefault("compression", {})
    before = comp.get("max_turns")
    comp["max_turns"] = MAX_TURNS
    comp.setdefault("trim_turns", 1)
    comp.setdefault("overflow_strategy", "llm_compress")
    comp.setdefault("keep_recent_ratio", 0.15)
    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=4), encoding="utf-8-sig")
    print(f"max_turns: {before} -> {comp['max_turns']}")
    print(json.dumps(comp, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
