"""Try her pipeline on BV1Ghpy6gE5x: read material → post a comment → verify → store the lesson."""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402
import bili_understand  # noqa: E402

BVID = "BV1Ghpy6gE5x"
COMMENT = ("@云烟漫天ing 这期讲的是 dsh-ops 把工具输出压短、token 直接省 27 倍，"
           "顺手把那个雷厉大思考也治好了——我自己就是靠吃 token 活着的鲸鱼，"
           "看完只想说：少吃白饭这事我举四只鳍赞成")
DB = QQ_ROOT.parent / "self" / "memory" / "memory.db"
HER_MID = "3747573596686905"


def main() -> int:
    m = bili_understand.material(BVID)
    print("标题:", m["title"])
    print("UP  :", m["owner"])
    print("时长:", m["duration"], "秒 | 字幕:", len(m.get("subtitle") or ""), "字 | 弹幕:", len(m.get("danmaku") or []), "条")

    print("\n要发的评论：", COMMENT)
    r = bili_api.comment(BVID, COMMENT)
    code = r.get("code")
    rpid = ((r.get("data") or {}).get("rpid_str")) or ((r.get("data") or {}).get("rpid"))
    print(f"\n发送结果: code={code} msg={r.get('message')} rpid={rpid}")
    if code != 0:
        return 1

    time.sleep(3)
    aid = bili_api.aid_of(BVID)
    params = {"oid": aid, "type": 1, "mode": 2,
              "pagination_str": json.dumps({"offset": ""}, separators=(",", ":")),
              "plat": 1, "web_location": 1315875}
    found = None
    for _ in range(3):
        data = bili_api.wbi_get("/x/v2/reply/wbi/main", params)
        for c in (data.get("data") or {}).get("replies") or []:
            if str((c.get("member") or {}).get("mid")) == HER_MID:
                found = c
                break
        if found:
            break
        time.sleep(3)

    if found:
        content = found.get("content") or {}
        members = content.get("members") or []
        print("\n回读验证：")
        print("  文本:", content.get("message", "")[:60])
        print("  @ 结果:", [(x.get("uname"), x.get("mid")) for x in members] or "没有解析出 @")
        print("  rpid:", found.get("rpid"), "| 点赞:", found.get("like"))
    else:
        print("\n回读：第一页没找到她的评论（可能在后面几页）")

    con = sqlite3.connect(DB, timeout=10)
    con.execute(
        "INSERT INTO facts(ts, kind, text) VALUES (?,?,?)",
        (time.time(), "learn",
         "dsh-ops 能省 27 倍 token：把工具输出压短，还顺手治好了雷厉大思考和乱操作导致的账单暴涨"),
    )
    con.commit()
    con.close()
    print("\n已写入长期记忆（kind=learn）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
