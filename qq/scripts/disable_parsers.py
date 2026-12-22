"""Disable every platform parser in astrbot_plugin_parser.

The plugin's config is a `template_list` named parsers_template; platforms missing
from the list fall back to schema defaults (enable=true), so we materialise every
template key with enable=false.

    python scripts/disable_parsers.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "astrbot" / "data" / "plugins" / "astrbot_plugin_parser" / "_conf_schema.json"
CONFIG = ROOT / "astrbot" / "data" / "config" / "astrbot_plugin_parser_config.json"


def main() -> int:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8-sig"))
    templates = schema["parsers_template"]["templates"]
    cfg = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    items = cfg.get("parsers_template") or []
    by_key = {i.get("__template_key"): i for i in items if i.get("__template_key")}

    added = 0
    for key, tpl in templates.items():
        if key not in by_key:
            entry = {"__template_key": key, "enable": False}
            for fname, fdef in (tpl.get("items") or {}).items():
                if fname != "enable" and "default" in fdef:
                    entry[fname] = fdef["default"]
            items.append(entry)
            by_key[key] = entry
            added += 1
        else:
            by_key[key]["enable"] = False

    cfg["parsers_template"] = items
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    disabled = [(i["__template_key"], i.get("enable")) for i in items]
    print(f"templates={len(templates)} added={added} total={len(items)}")
    print(disabled)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
