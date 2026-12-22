"""Try posting a GIF sticker as a comment image; verify what B站 stores."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402
import bili_sticker  # noqa: E402

BVID = "BV1Ghpy6gE5x"


def main() -> int:
    pack = bili_sticker.PACK_DIRS[0]
    gifs = sorted(pack.rglob("*.gif"))
    print(f"gif 数量: {len(gifs)}")
    if not gifs:
        return 1
    gif = gifs[0]
    print("试传:", gif.name, round(gif.stat().st_size / 1024), "KB")
    info = bili_sticker.upload(gif)
    print("upload:", json.dumps(info, ensure_ascii=False)[:200] if info else "失败")
    if not info or not info.get("img_src"):
        return 1

    aid = bili_api.aid_of(BVID)
    payload = {
        "oid": aid, "type": 1, "message": "表情包测试",
        "pictures": json.dumps([{"img_src": info["img_src"],
                                 "img_width": info["img_width"] or 200,
                                 "img_height": info["img_height"] or 200}], ensure_ascii=False),
        "csrf": bili_api.cookies()["bili_jct"], "plat": 1,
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
            pics = (c.get("content") or {}).get("pictures")
            print("回读 pictures:", json.dumps(pics, ensure_ascii=False)[:300])
            print("删除:", bili_api.del_comment(BVID, int(rpid)).get("code"))
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
