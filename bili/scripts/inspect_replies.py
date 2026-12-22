"""Inspect: did her reply to 带分数 land, and what types do msgfeed replies carry?"""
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
import bili_msg  # noqa: E402


def thread(bvid: str, root: int) -> None:
    aid = bili_api.aid_of(bvid)
    data = bili_api._open(
        f"https://api.bilibili.com/x/v2/reply/reply?type=1&oid={aid}&root={root}&ps=20&pn=1")
    replies = (data.get("data") or {}).get("replies") or []
    print(f"  thread {root}: {len(replies)} 条")
    for r in replies:
        m = r.get("member") or {}
        print(f"    {m.get('uname')}({m.get('mid')}): {(r.get('content') or {}).get('message','')[:50]}")


def raw_msgfeed() -> None:
    data = bili_api._open(
        "https://api.bilibili.com/x/msgfeed/reply?platform=web&build=0&mobi_app=web")
    items = ((data.get("data") or {}).get("items") or [])[:6]
    for it in items:
        user = it.get("user") or {}
        item = it.get("item") or {}
        print(f"  {user.get('nickname')}: type={it.get('type')} business={it.get('business_id')} "
              f"item_type={item.get('type')} oid={item.get('oid')} uri={str(item.get('uri'))[:50]} "
              f"root={item.get('root_id')} src={item.get('source_id')}")


def main() -> int:
    print("== 带分数 那条的楼 ==")
    thread("BV1gFnw6CEse", 321404144752)
    print("== msgfeed 原始字段 ==")
    raw_msgfeed()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
