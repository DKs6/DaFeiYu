"""Check whether her comments carry a real @mention (content.members)."""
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

HER_MID = "3747573596686905"


def scan(bvid: str) -> None:
    aid = bili_api.aid_of(bvid)
    for mode in (3, 2):
        params = {"oid": aid, "type": 1, "mode": mode,
                  "pagination_str": json.dumps({"offset": ""}, separators=(",", ":")),
                  "plat": 1, "web_location": 1315875}
        try:
            data = bili_api.wbi_get("/x/v2/reply/wbi/main", params)
        except Exception as exc:  # noqa: BLE001
            print("  err", exc)
            continue
        replies = (data.get("data") or {}).get("replies") or []
        print(f"  {bvid} mode={mode}: {len(replies)} 条")
        for r in replies[:15]:
            m = r.get("member") or {}
            if str(m.get("mid")) != HER_MID:
                continue
            content = r.get("content") or {}
            print(f"    hers: {content.get('message','')[:40]!r}")
            print(f"      members={content.get('members')}  at_time={content.get('at_time')}")


def main() -> int:
    for bvid in ("BV1gFnw6CEse", "BV1wtnJ6EES8"):
        scan(bvid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
