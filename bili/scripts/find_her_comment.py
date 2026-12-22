"""Search by keyword, then find her comment and show its @mention metadata."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402
import bili_search_web  # noqa: E402

HER_MID = "3747573596686905"


def scan(bvid: str) -> bool:
    aid = bili_api.aid_of(bvid)
    params = {"oid": aid, "type": 1, "mode": 2,
              "pagination_str": json.dumps({"offset": ""}, separators=(",", ":")),
              "plat": 1, "web_location": 1315875}
    try:
        data = bili_api.wbi_get("/x/v2/reply/wbi/main", params)
    except Exception:  # noqa: BLE001
        return False
    for r in (data.get("data") or {}).get("replies") or []:
        m = r.get("member") or {}
        if str(m.get("mid")) != HER_MID:
            continue
        c = r.get("content") or {}
        print(f"  {bvid}: {c.get('message','')[:50]!r}")
        print(f"    members={c.get('members')}")
        return True
    return False


def main(keyword: str) -> int:
    found = bili_search_web.search(keyword, 8)
    print(f"搜到 {len(found)} 条")
    for it in found:
        if scan(it["bvid"]):
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "大肥鱼小课堂"))
