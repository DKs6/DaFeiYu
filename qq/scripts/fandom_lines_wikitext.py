"""Inspect Fandom wikitext for 弗洛洛 Chinese voice lines (text only)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "cache" / "fururu_lines.json"
API = "https://wutheringwaves.fandom.com/api.php"
PAGE = "Phrolova/Voicelines/Chinese"
UA = {"User-Agent": "Mozilla/5.0 Chrome/126"}


def main() -> int:
    r = requests.get(API, params={"action": "parse", "page": PAGE,
                                  "prop": "wikitext", "format": "json"},
                     headers=UA, timeout=30)
    print("status", r.status_code)
    d = r.json()
    if "error" in d:
        print("API 错误:", d["error"])
        return 1
    wt = (d.get("parse") or {}).get("wikitext", {}).get("*", "")
    print("wikitext 长度:", len(wt))
    print("前 400 字:\n", wt[:400])
    cn = [ln.strip() for ln in wt.splitlines() if re.search(r"[\u4e00-\u9fa5]", ln)]
    print(f"\n中文行 {len(cn)}")
    for ln in cn[:15]:
        print("  ", ln[:70])
    OUT.write_text(json.dumps(cn, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
