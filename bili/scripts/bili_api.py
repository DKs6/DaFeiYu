"""B站写操作（点赞 / 收藏 / 评论 / 回复）走官方接口，cookie 从 Edge 里现取。

cookie 来源：`bili_web.get_cookies()`（CDP 从已登录的 Edge 里读），比翻加密 cookie 库可靠。

    python scripts/bili_api.py verify
    python scripts/bili_api.py like BV1xx411c7mD
    python scripts/bili_api.py fav  BV1xx411c7mD
    python scripts/bili_api.py comment BV1xx411c7mD "写点什么"
    python scripts/bili_api.py cookies --write     # 把 cookie 写进插件配置
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_web  # noqa: E402

CFG = QQ_ROOT / "astrbot" / "data" / "plugin_data" / "dafeiyu_bili" / "config.json"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
_cache: dict[str, str] = {}

# 她自己的账号（爱乱跑的大肥鱼）。写操作只允许在这个账号下发生，
# 防止浏览器登录成主人账号时，她不小心把评论/点赞发到主人名下。
BOT_MID = "3747573596686905"
_account_cache: dict = {"ts": 0.0, "mid": "", "uname": ""}


def current_account(force: bool = False) -> tuple[str, str]:
    """当前登录的 B站 账号 (mid, uname)；没登录返回 ('', '')。"""
    if not force and time.time() - _account_cache["ts"] < 300:
        return _account_cache["mid"], _account_cache["uname"]
    try:
        info = verify().get("data") or {}
    except Exception:  # noqa: BLE001
        info = {}
    mid = str(info.get("mid") or "") if info.get("isLogin") else ""
    uname = info.get("uname") or ""
    _account_cache.update({"ts": time.time(), "mid": mid, "uname": uname})
    return mid, uname


def write_allowed(force: bool = False) -> tuple[bool, str]:
    mid, uname = current_account(force)
    if not mid:
        return False, "B站 没登录（浏览器没开或登录态失效）"
    if mid != BOT_MID:
        return False, f"当前登录的是「{uname}」（{mid}），不是大肥鱼账号"
    return True, ""


def _guard() -> dict | None:
    ok, why = write_allowed()
    if ok:
        return None
    return {"code": -999, "message": f"写入被拦：{why}"}


def cookies(refresh: bool = False) -> dict[str, str]:
    """优先从浏览器现取；取不到就退回配置里存的（只读接口不需要 cookie）。"""
    global _cache
    if _cache and not refresh:
        return _cache
    try:
        fresh = bili_web.get_cookies()
    except Exception:  # noqa: BLE001
        fresh = {}
    if fresh.get("SESSDATA"):
        _cache = fresh
        # 顺手存一份到配置：浏览器关掉以后写操作还能用
        try:
            cfg = json.loads(CFG.read_text(encoding="utf-8-sig")) if CFG.exists() else {}
            if cfg.get("sessdata") != fresh.get("SESSDATA"):
                cfg.update({
                    "sessdata": fresh.get("SESSDATA", ""),
                    "bili_jct": fresh.get("bili_jct", ""),
                    "buvid3": fresh.get("buvid3", ""),
                    "cookie_source": "edge-cdp",
                    "cookie_updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                })
                CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    if not _cache.get("SESSDATA"):
        try:
            cfg = json.loads(CFG.read_text(encoding="utf-8-sig")) if CFG.exists() else {}
            for key, field in (("SESSDATA", "sessdata"), ("bili_jct", "bili_jct"), ("buvid3", "buvid3")):
                if cfg.get(field):
                    _cache[key] = cfg[field]
        except Exception:  # noqa: BLE001
            pass
    return _cache


def _cookie_header() -> str:
    c = cookies()
    return "; ".join(f"{k}={v}" for k, v in c.items() if k in
                     ("SESSDATA", "bili_jct", "buvid3", "buvid4", "DedeUserID", "sid"))


def _open(url: str, data: dict | None = None, method: str | None = None) -> dict:
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, data=body, method=method or ("POST" if body else "GET"), headers={
        "User-Agent": UA,
        "Referer": "https://www.bilibili.com/",
        "Origin": "https://www.bilibili.com",
        "Cookie": _cookie_header(),
        "Content-Type": "application/x-www-form-urlencoded",
    })
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=20) as resp:
        return json.load(resp)


def verify() -> dict:
    return _open("https://api.bilibili.com/x/web-interface/nav")


def aid_of(bvid: str) -> int:
    data = _open(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}")
    return int((data.get("data") or {}).get("aid") or 0)


def like(bvid: str, on: bool = True) -> dict:
    # --- account guard ---
    if (g := _guard()):
        return g
    aid = aid_of(bvid)
    return _open("https://api.bilibili.com/x/web-interface/archive/like",
                 {"aid": aid, "like": 1 if on else 2, "csrf": cookies()["bili_jct"]})


def fav(bvid: str) -> dict:
    # --- account guard ---
    if (g := _guard()):
        return g
    """收藏到「默认收藏夹」。"""
    aid = aid_of(bvid)
    csrf = cookies()["bili_jct"]
    folders = _open("https://api.bilibili.com/x/v3/fav/folder/created/list-all?"
                    "up_mid=" + cookies().get("DedeUserID", ""))
    flist = (folders.get("data") or {}).get("list") or []
    fid = flist[0]["id"] if flist else None
    if not fid:
        return {"code": -1, "message": "没有可用的收藏夹"}
    return _open("https://api.bilibili.com/x/v3/fav/resource/deal", {
        "rid": aid, "type": 2, "add_media_ids": fid, "del_media_ids": "",
        "csrf": csrf,
    })


def fav_folders(mid: str) -> list[dict]:
    """看某个用户的收藏夹列表（公开收藏夹不需要登录也能读）。"""
    data = _open("https://api.bilibili.com/x/v3/fav/folder/created/list-all?"
                 f"up_mid={mid}")
    return (data.get("data") or {}).get("list") or []


def fav_items(media_id: int, limit: int = 20) -> list[dict]:
    """读一个收藏夹里的视频。"""
    out: list[dict] = []
    pn = 1
    max_pages = max(5, (limit + 19) // 20)
    while len(out) < limit and pn <= max_pages:
        data = _open("https://api.bilibili.com/x/v3/fav/resource/list?"
                     f"media_id={media_id}&pn={pn}&ps=20&platform=web")
        rows = (data.get("data") or {}).get("medias") or []
        if not rows:
            break
        for r in rows:
            out.append({
                "bvid": r.get("bvid") or "",
                "aid": int(r.get("id") or 0),
                "title": (r.get("title") or "").strip(),
                "owner": ((r.get("upper") or {}).get("name") or "").strip(),
                "intro": (r.get("intro") or "").strip()[:120],
                "fav_time": r.get("fav_time") or 0,
            })
        pn += 1
    return out[:limit]


def owner_favs(mid: str, limit: int = 30) -> tuple[list[dict], str]:
    """读主人收藏过的视频：先列收藏夹，再按最近收藏汇总。

    返回 (视频列表, 说明)。拿不到就返回空列表 + 原因。
    """
    try:
        folders = fav_folders(mid)
    except Exception as exc:  # noqa: BLE001
        return [], f"取收藏夹失败：{exc}"
    if not folders:
        return [], "没有公开收藏夹（可能是私密）"
    picked: list[dict] = []
    folders_sorted = sorted(folders, key=lambda x: -(x.get("media_count") or 0))
    pick_folders = folders_sorted if limit > 60 else folders_sorted[:3]
    for f in pick_folders:
        try:
            picked += fav_items(int(f.get("id")), limit)
        except Exception:  # noqa: BLE001
            continue
    seen, out = set(), []
    for v in sorted(picked, key=lambda x: -int(x.get("fav_time") or 0)):
        if v["bvid"] in seen:
            continue
        seen.add(v["bvid"])
        out.append(v)
        if len(out) >= limit:
            break
    return out, ""


def comment(bvid: str, text: str, root: int | None = None, parent: int | None = None,
            pictures: list[dict] | None = None) -> dict:
    # --- account guard ---
    if (g := _guard()):
        return g
    aid = aid_of(bvid)
    data = {"oid": aid, "type": 1, "message": text, "csrf": cookies()["bili_jct"],
            "plat": 1}
    if root is not None:
        data["root"] = root
    if parent is not None:
        data["parent"] = parent
    if pictures:
        data["pictures"] = json.dumps(pictures, ensure_ascii=False)
    return _open("https://api.bilibili.com/x/v2/reply/add", data)


def comment_opus(opus_id: str | int, text: str, root: int | None = None,
                 parent: int | None = None, pictures: list[dict] | None = None) -> dict:
    # --- account guard ---
    if (g := _guard()):
        return g
    """给一条动态（opus）的评论回一句。

    注意：必须先把 opus id 解析成 rid（如 412851696）+ comment_type（常见 11），
    直接拿 opus id 当 oid 用会发到不存在的地方。
    """
    oid, ctype = resolve_opus(opus_id)
    if not oid:
        return {"code": -1, "message": "解析 opus 失败"}
    data = {"oid": oid, "type": ctype, "message": text,
            "csrf": cookies()["bili_jct"], "plat": 1}
    if root is not None:
        data["root"] = root
    if parent is not None:
        data["parent"] = parent
    if pictures:
        data["pictures"] = json.dumps(pictures, ensure_ascii=False)
    return _open("https://api.bilibili.com/x/v2/reply/add", data)


def reply_to_comment(bvid: str, target_text: str, text: str) -> dict:
    # --- account guard ---
    if (g := _guard()):
        return g
    """回复评论区里第一条包含 target_text 的评论（找不到就发普通评论）。"""
    aid = aid_of(bvid)
    try:
        data = _open(f"https://api.bilibili.com/x/v2/reply?type=1&oid={aid}&sort=2&ps=20")
        replies = (data.get("data") or {}).get("replies") or []
        hit = None
        for r in replies:
            msg = (r.get("content") or {}).get("message") or ""
            if target_text[:20] and target_text[:20] in msg:
                hit = r
                break
        if not hit:
            return comment(bvid, text)
        return comment(bvid, text, root=int(hit["rpid"]), parent=int(hit["rpid"]))
    except Exception:  # noqa: BLE001
        return comment(bvid, text)


MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40, 61,
    26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36,
    20, 34, 44, 52,
]
_wbi_cache: dict[str, str] = {}
_wbi_ts = 0.0


def _wbi_mixin() -> str:
    """WBI 的 mixin key：从 nav 接口的 wbi_img 里取 img/sub 两个 key 再打乱。"""
    global _wbi_cache, _wbi_ts
    if _wbi_cache and time.time() - _wbi_ts < 3600:
        return _wbi_cache["mixin"]
    data = _open("https://api.bilibili.com/x/web-interface/nav")
    wbi = (data.get("data") or {}).get("wbi_img") or {}
    img = (wbi.get("img_url") or "").rsplit("/", 1)[-1].split(".")[0]
    sub = (wbi.get("sub_url") or "").rsplit("/", 1)[-1].split(".")[0]
    raw = img + sub
    mixin = "".join(raw[i] for i in MIXIN_KEY_ENC_TAB if i < len(raw))[:32]
    _wbi_cache = {"mixin": mixin, "img": img, "sub": sub}
    _wbi_ts = time.time()
    return mixin


def wbi_sign(params: dict) -> str:
    """给参数加上 wts 和 w_rid，返回查询串。"""
    import hashlib

    p = dict(params)
    p["wts"] = int(time.time())
    items = sorted(p.items())
    clean = {k: "".join(ch for ch in str(v) if ch not in "!'()*") for k, v in items}
    query = urllib.parse.urlencode(clean)
    mixin = _wbi_mixin()
    p["w_rid"] = hashlib.md5((query + mixin).encode()).hexdigest()
    return urllib.parse.urlencode(sorted(p.items()))


def wbi_get(path: str, params: dict) -> dict:
    return _open(f"https://api.bilibili.com{path}?{wbi_sign(params)}")


def resolve_opus(opus_id: str | int) -> tuple[int | None, int]:
    """把 opus 链接里的 id 换成评论接口真正要的 (oid, type)。

    实测：opus/1261491990076325911 → rid_str=412851696, comment_type=11。
    直接用 opus id + type=17 会返回 -404「啥都木有」。
    """
    try:
        data = _open("https://api.bilibili.com/x/polymer/web-dynamic/v1/opus/detail"
                     f"?timezone_offset=-480&id={opus_id}")
        basic = (((data.get("data") or {}).get("item") or {}).get("basic") or {})
        rid = basic.get("rid_str") or basic.get("comment_id_str")
        ctype = int(basic.get("comment_type") or 11)
        if rid:
            return int(rid), ctype
    except Exception:  # noqa: BLE001
        pass
    return None, 11


def opus_comments(opus_id: str | int, limit: int = 10) -> list[dict]:
    """读一条动态（opus）下面的评论。"""
    oid, ctype = resolve_opus(opus_id)
    if not oid:
        return []
    params = {
        "oid": oid,
        "type": ctype,
        "mode": 3,
        "pagination_str": json.dumps({"offset": ""}, separators=(",", ":")),
        "plat": 1,
        "web_location": 1315875,
    }
    data = wbi_get("/x/v2/reply/wbi/main", params)
    replies = (data.get("data") or {}).get("replies") or []
    out = []
    for r in replies[:limit]:
        m = r.get("member") or {}
        out.append({
            "rpid": r.get("rpid"),
            "user": m.get("uname") or "",
            "mid": str(m.get("mid") or ""),
            "text": ((r.get("content") or {}).get("message") or "")[:100],
            "rcount": r.get("rcount") or 0,
        })
    return out


def video_comments(bvid: str, limit: int = 10) -> list[dict]:
    """读视频评论（同样走 WBI 接口，顺便验证签名是否有效）。"""
    aid = aid_of(bvid)
    params = {
        "oid": aid,
        "type": 1,
        "mode": 3,
        "pagination_str": json.dumps({"offset": ""}, separators=(",", ":")),
        "plat": 1,
        "web_location": 1315875,
    }
    data = wbi_get("/x/v2/reply/wbi/main", params)
    replies = (data.get("data") or {}).get("replies") or []
    out = []
    for r in replies[:limit]:
        m = r.get("member") or {}
        out.append({
            "rpid": r.get("rpid"),
            "user": m.get("uname") or "",
            "text": ((r.get("content") or {}).get("message") or "")[:100],
            "rcount": r.get("rcount") or 0,
        })
    return out


def post_dynamic(text: str, pics: list[dict] | None = None) -> dict:
    # --- account guard ---
    if (g := _guard()):
        return g
    """发一条动态；pics 传了就是带图/带 GIF 的动态。

    必须用 **JSON body** + `csrf` 放 query（照 web 客户端的写法）；
    用表单 `dyn_req=` 会一直 -400 请求错误。
    """
    dyn = {
        "content": {"contents": [{"raw_text": text, "type": 1, "biz_id": ""}]},
        "scene": 1,
        "meta": {"app_meta": {"from": "create.dynamic.web", "mobi_app": "web"}},
        "attach_card": None,
    }
    if pics:
        dyn["pics"] = pics
    csrf = cookies()["bili_jct"]
    body = json.dumps({"dyn_req": dyn}, ensure_ascii=False).encode()
    req = urllib.request.Request(
        f"https://api.bilibili.com/x/dynamic/feed/create/dyn?csrf={csrf}",
        data=body, method="POST",
        headers={"User-Agent": UA, "Referer": "https://t.bilibili.com/",
                 "Origin": "https://t.bilibili.com",
                 "Cookie": _cookie_header(), "Content-Type": "application/json"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=30) as resp:
        return json.load(resp)


def del_dynamic(dyn_id: str | int) -> dict:
    # --- account guard ---
    if (g := _guard()):
        return g
    """删动态：JSON body `dyn_id` + csrf 放 query（用 dynamic_id 会 4101001）。"""
    csrf = cookies()["bili_jct"]
    body = json.dumps({"dyn_id": str(dyn_id)}).encode()
    req = urllib.request.Request(
        f"https://api.bilibili.com/x/dynamic/feed/operate/remove?csrf={csrf}",
        data=body, method="POST",
        headers={"User-Agent": UA, "Referer": "https://t.bilibili.com/",
                 "Cookie": _cookie_header(), "Content-Type": "application/json"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=30) as resp:
        return json.load(resp)


def del_comment(bvid: str, rpid: int, oid: int | None = None, ctype: int = 1) -> dict:
    # --- account guard ---
    if (g := _guard()):
        return g
    """删自己的评论；oid 不传就按 bvid 查 aid。ctype: 1=视频 17=动态。"""
    target = oid if oid is not None else aid_of(bvid)
    return _open("https://api.bilibili.com/x/v2/reply/del",
                 {"oid": target, "type": ctype, "rpid": rpid, "csrf": cookies()["bili_jct"]})


def write_cookies() -> None:
    c = cookies(refresh=True)
    cfg = json.loads(CFG.read_text(encoding="utf-8-sig")) if CFG.exists() else {}
    cfg.update({
        "sessdata": c.get("SESSDATA", ""),
        "bili_jct": c.get("bili_jct", ""),
        "buvid3": c.get("buvid3", ""),
        "cookie_source": "edge-cdp",
        "cookie_updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    CFG.parent.mkdir(parents=True, exist_ok=True)
    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print("cookie 已写入配置")


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "verify"
    if cmd == "verify":
        data = verify()
        info = data.get("data") or {}
        print("code:", data.get("code"), "| login:", info.get("isLogin"),
              "| user:", info.get("uname"), "| level:", info.get("level"))
    elif cmd == "cookies":
        c = cookies(refresh=True)
        print({k: len(v) for k, v in c.items() if k in ("SESSDATA", "bili_jct", "buvid3")})
        if "--write" in argv:
            write_cookies()
    elif cmd == "like":
        print(like(argv[1]))
    elif cmd == "fav":
        print(fav(argv[1]))
    elif cmd == "comment":
        print(comment(argv[1], argv[2]))
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
