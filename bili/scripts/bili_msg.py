"""B站消息接口：谁回了她、谁 @ 了她。

    python scripts/bili_msg.py replies
    python scripts/bili_msg.py at
"""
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


def _items(kind: str, limit: int = 20) -> list[dict]:
    """kind: reply | at。返回简化后的条目。"""
    url = ("https://api.bilibili.com/x/msgfeed/reply?platform=web&build=0&mobi_app=web"
           if kind == "reply" else
           "https://api.bilibili.com/x/msgfeed/at?platform=web&build=0&mobi_app=web")
    data = bili_api._open(url)
    items = ((data.get("data") or {}).get("items") or [])[:limit]
    out = []
    for it in items:
        user = (it.get("user") or {})
        item = it.get("item") or {}
        out.append({
            "id": str(it.get("id_str") or it.get("id") or ""),
            "time": it.get("reply_time") or it.get("timestamp") or 0,
            "user": user.get("nickname") or "",
            "mid": str(user.get("mid") or ""),
            "text": (item.get("source_content") or item.get("content") or "")[:200],
            "target": (item.get("title") or "")[:80],
            "uri": item.get("uri") or "",
            "oid": item.get("oid") or 0,
            "root": item.get("root_id") or item.get("root") or 0,
            "parent": item.get("source_id") or item.get("parent") or 0,
            "bvid": _bvid(item),
            "opus": _opus(item),
            "kind": item.get("type") or "",
        })
    return out


def _bvid(item: dict) -> str:
    uri = item.get("uri") or ""
    if "bilibili.com/video/" in uri:
        return uri.split("/video/")[1].split("?")[0].split("/")[0]
    return ""


def _opus(item: dict) -> str:
    """动态（opus）的 id，静态图文/动态评论都在这个底下。"""
    uri = item.get("uri") or ""
    if "/opus/" in uri:
        return uri.split("/opus/")[1].split("#")[0].split("?")[0].split("/")[0]
    return ""


def replies(limit: int = 20) -> list[dict]:
    try:
        return _items("reply", limit)
    except Exception:  # noqa: BLE001
        return []


def ats(limit: int = 20) -> list[dict]:
    try:
        return _items("at", limit)
    except Exception:  # noqa: BLE001
        return []


def main(argv: list[str]) -> int:
    kind = argv[0] if argv else "replies"
    items = replies() if kind == "replies" else ats()
    print(f"{len(items)} 条")
    for it in items[:8]:
        ts = time.strftime("%m-%d %H:%M", time.localtime(it["time"])) if it["time"] else "?"
        print(f"  [{ts}] {it['user']}({it['mid']}) → {it['text'][:50]!r} "
              f"| BV={it['bvid']} root={it['root']} parent={it['parent']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
