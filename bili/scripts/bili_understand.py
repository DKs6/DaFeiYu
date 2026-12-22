"""把一条视频"看懂"：简介 + 标签 + 官方字幕 + 弹幕 + 热评 + 抽帧看画面（参考 dsh-bili-whale 的六路思路）。

    python scripts/bili_understand.py BV1xx411c7mD          # 六路（含抽帧）
    python scripts/bili_understand.py BV1xx --no-frames     # 只走文字五路
    python scripts/bili_understand.py BV1xx --substrip      # 没字幕轨、画面有硬字幕：整片台词拼一张

抽帧用的是 B站 自带的 videoshot 雪碧图（10x10 格、每格 480x270），
不下载视频、不依赖 ffmpeg；拼图落在 `bili/frames/<bvid>/montage.jpg`。
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402


def _get(url: str) -> dict:
    return bili_api._open(url)


def view(bvid: str) -> dict:
    data = _get(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}")
    return data.get("data") or {}


def _looks_related(subtitle: str, title: str, desc: str) -> bool:
    """字幕和标题/简介得有一点词重合，否则八成是 B站 给错了 AI 字幕。"""
    pool = f"{title}{desc}"
    if not subtitle or not pool:
        return bool(subtitle)
    grams = {pool[i:i + 2] for i in range(len(pool) - 1)}
    hits = sum(1 for g in grams if g in subtitle)
    return hits >= 2


def subtitle_text(bvid: str, cid: int, limit: int = 1200,
                  title: str = "", desc: str = "") -> str:
    try:
        data = _get(f"https://api.bilibili.com/x/player/v2?bvid={bvid}&cid={cid}")
        subs = ((data.get("data") or {}).get("subtitle") or {}).get("subtitles") or []
        if not subs:
            return ""
        # 优先中文轨（ai-zh / zh-CN）
        subs = sorted(subs, key=lambda s: 0 if str(s.get("lan", "")).startswith("zh") else 1)
        url = subs[0].get("subtitle_url") or ""
        if url.startswith("//"):
            url = "https:" + url
        if not url:
            return ""
        import urllib.request

        req = urllib.request.Request(url, headers={"User-Agent": bili_api.UA,
                                                   "Referer": "https://www.bilibili.com/"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=20) as resp:
            body = json.load(resp)
        parts = [seg.get("content", "") for seg in (body.get("body") or [])]
        text = "".join(parts)
        if not _looks_related(text, title, desc):
            return ""      # 字幕和视频对不上，丢掉，免得她瞎评论
        return text[:limit]
    except Exception:  # noqa: BLE001
        return ""


def danmaku_sample(cid: int, top: int = 12) -> list[str]:
    try:
        import urllib.request

        req = urllib.request.Request(
            f"https://api.bilibili.com/x/v1/dm/list.so?oid={cid}",
            headers={"User-Agent": bili_api.UA, "Referer": "https://www.bilibili.com/"},
        )
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=20) as resp:
            xml = resp.read().decode("utf-8", "replace")
        texts = re.findall(r"<d [^>]*>([^<]{2,40})</d>", xml)
        counts: dict[str, int] = {}
        for t in texts:
            counts[t] = counts.get(t, 0) + 1
        return [t for t, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:top]]
    except Exception:  # noqa: BLE001
        return []


def comments(aid: int, n: int = 5) -> list[str]:
    try:
        data = _get(f"https://api.bilibili.com/x/v2/reply?type=1&oid={aid}&sort=2&ps={n}")
        return [r["content"]["message"][:100] for r in ((data.get("data") or {}).get("replies") or [])[:n]]
    except Exception:  # noqa: BLE001
        return []


# ---------------------------------------------------------------- 第六路：抽帧看画面
# 用 B站 自己的截图雪碧图：一次请求拿到整条视频的 10x10 格缩略图，不下载视频。
# 拼图给"看得见图"的模型当第六路素材；模型看不见图时只多一行文字，主流程不受影响。
FRAMES_ROOT = ROOT / "frames"      # DaFeiYu/bili/frames/<bvid>/
FRAME_KEEP = 200                   # 只留最近 200 条视频的截图，别把磁盘刷满


def _fetch_bytes(url: str, dest: Path) -> Path | None:
    """拉二进制（雪碧图）。失败返回 None——第六路是加分项，不能把前五路带死。"""
    import urllib.request

    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": bili_api.UA, "Referer": "https://www.bilibili.com/"}
        )
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=30) as resp:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(resp.read())
        return dest
    except Exception:  # noqa: BLE001
        return None


def videoshot(bvid: str, cid: int) -> dict:
    """B站 自带的截图雪碧图：cols x rows 格，index 是每格对应第几秒（不少视频给空）。"""
    try:
        data = _get(f"https://api.bilibili.com/x/player/videoshot?bvid={bvid}&cid={cid}")
    except Exception:  # noqa: BLE001
        return {}
    d = data.get("data") or {}
    images = d.get("image") or []
    if not images:
        return {}
    url = images[0]
    if url.startswith("//"):
        url = "https:" + url
    return {
        "url": url,
        "cols": int(d.get("img_x_len") or 10),
        "rows": int(d.get("img_y_len") or 10),
        "cell_w": int(d.get("img_x_size") or 480),
        "cell_h": int(d.get("img_y_size") or 270),
        "index": [int(x) for x in (d.get("index") or [])],
    }


def _cell_times(shot: dict, duration: float, cells: int) -> list[int]:
    """每格大概第几秒：优先用接口给的 index，没有就按总时长均分。"""
    idx = shot.get("index") or []
    if len(idx) >= cells:
        return [int(t) for t in idx[:cells]]
    step = (duration or 0) / max(cells - 1, 1)
    return [int(round(i * step)) for i in range(cells)]


def _sprite(bvid: str, cid: int, refresh: bool = False):
    """雪碧图元信息 + 已经打开的 PIL 图；缺 Pillow / 接口挂 / 图坏了都返回 None。"""
    try:
        from PIL import Image
    except Exception:  # noqa: BLE001
        return None
    shot = videoshot(bvid, cid)
    if not shot:
        return None
    sprite = FRAMES_ROOT / bvid / "sprite.jpg"
    if refresh or not sprite.exists():
        sprite = _fetch_bytes(shot["url"], sprite)
        if sprite is None:
            return None
    try:
        return shot, Image.open(sprite).convert("RGB")
    except Exception:  # noqa: BLE001
        return None


def _prune_frames(keep: int = FRAME_KEEP) -> None:
    try:
        if not FRAMES_ROOT.is_dir():
            return
        dirs = sorted(
            (p for p in FRAMES_ROOT.iterdir() if p.is_dir()),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old in dirs[keep:]:
            shutil.rmtree(old, ignore_errors=True)
    except Exception:  # noqa: BLE001
        pass


def frames(bvid: str, cid: int, duration: float = 0, picks: int = 12,
           cols: int = 4, tile: int = 720, refresh: bool = False) -> dict:
    """抽 picks 帧拼成一张联络表（默认 4 列 x 3 行，每格 720px，够看清界面上的字）。

    返回 {"montage": 路径, "times": [秒...], "count": n}；
    没 cid / 没 Pillow / 接口挂了 / 写不进盘，一律返回 {}，调用方不用 try。
    """
    if not cid:
        return {}
    out_dir = FRAMES_ROOT / bvid
    montage = out_dir / "montage.jpg"
    meta_path = out_dir / "frames.json"
    if not refresh and montage.exists() and meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text("utf-8"))
            meta["cached"] = True
            return meta
        except Exception:  # noqa: BLE001
            pass

    got = _sprite(bvid, cid, refresh=refresh)
    if got is None:
        return {}
    shot, sheet = got
    try:
        from PIL import Image

        cw, ch = shot["cell_w"], shot["cell_h"]
        cells = shot["cols"] * shot["rows"]
        times = _cell_times(shot, duration, cells)
        picks = max(1, min(picks, cells))
        slots = sorted({int(round(i * (cells - 1) / max(picks - 1, 1))) for i in range(picks)})
        rows = (len(slots) + cols - 1) // cols
        tw, th = tile, int(round(tile * ch / cw))
        canvas = Image.new("RGB", (cols * tw, rows * th), (18, 18, 18))
        for k, slot in enumerate(slots):
            x = (slot % shot["cols"]) * cw
            y = (slot // shot["cols"]) * ch
            cell = sheet.crop((x, y, x + cw, y + ch)).resize((tw, th), Image.LANCZOS)
            canvas.paste(cell, ((k % cols) * tw, (k // cols) * th))
        out_dir.mkdir(parents=True, exist_ok=True)
        canvas.save(montage, quality=88, optimize=True)
    except Exception:  # noqa: BLE001
        return {}

    meta = {
        "montage": str(montage),
        "times": [times[s] for s in slots],
        "count": len(slots),
        "cols": cols,
        "cached": False,
    }
    try:
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")
    except Exception:  # noqa: BLE001
        pass
    _prune_frames()
    return meta


def substrip(bvid: str, cid: int, duration: float = 0, keep: int = 48,
             band_top: float = 0.76, cols: int = 4, width: int = 640) -> dict:
    """没字幕轨、但画面里烧了硬字幕：把每格底部的字幕带裁下来，按时间拼成一张。

    雪碧图每格只有 480x270，字不会太清楚，但够读出"这句在说什么"；
    要整片逐句台词还是得人工看（或以后换 ffmpeg 抓高码率帧）。
    """
    if not cid:
        return {}
    got = _sprite(bvid, cid)
    if got is None:
        return {}
    shot, sheet = got
    try:
        from PIL import Image

        cw, ch = shot["cell_w"], shot["cell_h"]
        cells = shot["cols"] * shot["rows"]
        times = _cell_times(shot, duration, cells)
        keep = max(1, min(keep, cells))
        slots = sorted({int(round(i * (cells - 1) / max(keep - 1, 1))) for i in range(keep)})
        top = int(ch * band_top)
        band_h = max(1, int(round((ch - top) * width / cw)))
        rows = (len(slots) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * width, rows * band_h), (0, 0, 0))
        for k, slot in enumerate(slots):
            x = (slot % shot["cols"]) * cw
            y = (slot // shot["cols"]) * ch
            strip = sheet.crop((x, y + top, x + cw, y + ch)).resize((width, band_h), Image.LANCZOS)
            canvas.paste(strip, ((k % cols) * width, (k // cols) * band_h))
        out = FRAMES_ROOT / bvid / "substrip.jpg"
        out.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out, quality=90, optimize=True)
        meta = {"substrip": str(out), "times": [times[s] for s in slots], "count": len(slots)}
        (out.parent / "substrip.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), "utf-8"
        )
        return meta
    except Exception:  # noqa: BLE001
        return {}


def material(bvid: str, with_frames: bool = True) -> dict:
    v = view(bvid)
    aid, cid = int(v.get("aid") or 0), int(v.get("cid") or 0)
    dur = v.get("duration", 0)
    mat = {
        "bvid": bvid,
        "aid": aid,
        "cid": cid,
        "title": v.get("title", ""),
        "owner": (v.get("owner") or {}).get("name", ""),
        "desc": (v.get("desc") or "")[:300],
        "tags": [t.get("tag_name", "") for t in (v.get("tags") or [])][:8] if v.get("tags") else [],
        "subtitle": subtitle_text(
            bvid, cid, title=v.get("title", ""), desc=(v.get("desc") or "")[:300]
        ) if cid else "",
        "danmaku": danmaku_sample(cid) if cid else [],
        "comments": comments(aid),
        "duration": dur,
    }
    # 第六路：抽帧拼图。失败返回 {}，前五路照常。
    if with_frames and cid:
        mat["frames"] = frames(bvid, cid, duration=dur)
    return mat


def brief(dict_: dict) -> str:
    parts = [f"标题：{dict_['title']}", f"UP：{dict_['owner']}"]
    if dict_.get("desc"):
        parts.append(f"简介：{dict_['desc']}")
    if dict_.get("tags"):
        parts.append("标签：" + "、".join(dict_["tags"]))
    if dict_.get("subtitle"):
        parts.append("字幕节选：" + dict_["subtitle"][:600])
    if dict_.get("danmaku"):
        parts.append("弹幕热词：" + " / ".join(dict_["danmaku"][:8]))
    if dict_.get("comments"):
        parts.append("热评：" + " | ".join(dict_["comments"][:3]))
    fr = dict_.get("frames") or {}
    if fr.get("montage"):
        times = "/".join(str(t) for t in (fr.get("times") or [])[:12])
        parts.append(
            f"画面：{fr.get('count', 0)} 帧拼图（第 {times} 秒，从左到右、从上到下按时间）"
        )
    return "\n".join(parts)


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    bvid = args[0] if args else "BV1EPnG6DEJC"
    m = material(bvid, with_frames="--no-frames" not in argv)
    print(json.dumps({k: (v if k != "subtitle" else v[:80] + "…" if v else "") for k, v in m.items()},
                     ensure_ascii=False, indent=2))
    print("\n--- brief ---")
    print(brief(m))
    if "--substrip" in argv:
        meta = substrip(bvid, int(m.get("cid") or 0), duration=m.get("duration") or 0)
        print("\n--- substrip ---")
        print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
