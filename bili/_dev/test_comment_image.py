"""Can a comment carry an image? Try the undocumented `pictures` param and read it back."""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402

BVID = "BV1Ghpy6gE5x"
IMG = "https://i0.hdslb.com/bfs/emote/3087d273a78ccaff4bb1e9972e2ba2a7583c9f11.png"


def main() -> int:
    aid = bili_api.aid_of(BVID)
    payload = {
        "oid": aid, "type": 1,
        "message": "图片评论测试",
        "pictures": json.dumps([{"img_src": IMG, "img_width": 162, "img_height": 162}],
                               ensure_ascii=False),
        "csrf": bili_api.cookies()["bili_jct"],
        "plat": 1,
    }
    r = bili_api._open("https://api.bilibili.com/x/v2/reply/add", payload)
    print("post code:", r.get("code"), "| msg:", r.get("message"))
    rpid = (r.get("data") or {}).get("rpid")
    if not rpid:
        return 1
    time.sleep(3)
    d = bili_api.wbi_get("/x/v2/reply/wbi/main", {
        "oid": aid, "type": 1, "mode": 2,
        "pagination_str": json.dumps({"offset": ""}, separators=(",", ":")),
        "plat": 1, "web_location": 1315875,
    })
    for c in (d.get("data") or {}).get("replies") or []:
        if c.get("rpid") == rpid:
            content = c.get("content") or {}
            print("回读 message:", content.get("message"))
            print("回读 pictures:", content.get("pictures"))
            print("删除:", bili_api.del_comment(BVID, int(rpid)).get("code"))
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
