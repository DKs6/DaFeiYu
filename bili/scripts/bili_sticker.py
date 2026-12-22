"""把本地的「大肥鱼二创表情包」传到 B站 CDN，拿回可用的图片地址。

B站 评论支持 `pictures` 字段（实测可行），但图片必须在他家 CDN 上，
所以先用 `/x/dynamic/feed/draw/upload_bfs` 传一遍，再把地址记在缓存里复用。

    python scripts/bili_sticker.py --list          # 有哪些本地表情
    python scripts/bili_sticker.py --upload 5      # 传 5 张
"""
from __future__ import annotations

import json
import mimetypes
import sys
import time
import urllib.request
import uuid
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402

PACK_DIRS = [
    QQ_ROOT / "astrbot" / "data" / "plugin_data" / "meme_manager" / "packs" / "blue-fat-fish-meme-pack",
    QQ_ROOT / "astrbot" / "data" / "plugin_data" / "meme_manager" / "packs" / "deepseek-fanart-meme-pack",
]
CACHE = ROOT / "bili_stickers.json"
STATIC_DIR = ROOT / "stickers_static"
MAX_BYTES = 8 * 1024 * 1024


def gif_first_frame(gif: Path) -> Path | None:
    """B站 评论区不许发动图（49044 无评论动图发送权限），只能把首帧抽成静态图。"""
    try:
        from PIL import Image

        STATIC_DIR.mkdir(parents=True, exist_ok=True)
        out = STATIC_DIR / (gif.stem.replace(" ", "_") + ".png")
        if out.exists() and out.stat().st_mtime > gif.stat().st_mtime:
            return out
        with Image.open(gif) as im:
            im.seek(0)
            frame = im.convert("RGBA")
            frame.thumbnail((480, 480))
            frame.save(out, "PNG")
        return out
    except Exception as exc:  # noqa: BLE001
        print(f"  抽帧失败 {gif.name}: {exc}")
        return None


def _load() -> dict:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _save(data: dict) -> None:
    CACHE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def list_local(limit: int = 0) -> list[Path]:
    out: list[Path] = []
    for d in PACK_DIRS:
        if not d.exists():
            continue
        for p in d.rglob("*"):
            if p.suffix.lower() in (".png", ".jpg", ".jpeg") and p.stat().st_size <= MAX_BYTES:
                out.append(p)
    return out[:limit] if limit else out


def _multipart(fields: dict[str, str], file_path: Path) -> tuple[bytes, str]:
    boundary = "----dafeiyu" + uuid.uuid4().hex
    parts: list[bytes] = []
    for k, v in fields.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    ctype = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
    # 注意：字段名必须是 file_up，用 file 会返回 4100001 参数错误
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file_up\"; "
        f"filename=\"{file_path.name}\"\r\nContent-Type: {ctype}\r\n\r\n".encode())
    parts.append(file_path.read_bytes())
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def upload(path: Path) -> dict | None:
    body, ctype = _multipart(
        {"biz": "draw", "category": "daily", "csrf": bili_api.cookies()["bili_jct"]}, path)
    req = urllib.request.Request(
        "https://api.bilibili.com/x/dynamic/feed/draw/upload_bfs?biz=draw&category=daily",
        data=body, method="POST",
        headers={"User-Agent": bili_api.UA, "Referer": "https://www.bilibili.com/",
                 "Cookie": bili_api._cookie_header(), "Content-Type": ctype},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=60) as resp:
        data = json.load(resp)
    if data.get("code") != 0:
        print(f"  上传失败 {path.name}: {data.get('code')} {data.get('message')}")
        return None
    d = data.get("data") or {}
    return {
        "img_src": d.get("image_url") or d.get("url") or "",
        "img_width": d.get("image_width") or 0,
        "img_height": d.get("image_height") or 0,
        "local": str(path.relative_to(ROOT)),
        "ts": time.time(),
    }


def ensure_pool(count: int = 8) -> dict:
    """保证缓存里至少有 count 张可用表情（gif 抽首帧后上传）。"""
    cache = _load()
    if len(cache) >= count:
        return cache
    gifs = sorted((p for d in PACK_DIRS if d.exists() for p in d.rglob("*.gif")),
                  key=lambda p: p.stat().st_size)
    static = list_local()
    candidates = gifs + static
    for p in candidates:
        if len(cache) >= count:
            break
        key = str(p.relative_to(ROOT))
        if key in cache:
            continue
        target = gif_first_frame(p) if p.suffix.lower() == ".gif" else p
        if target is None:
            continue
        info = upload(target)
        if info and info["img_src"]:
            info["source"] = key
            cache[key] = info
            print(f"  上传 {target.name} → {info['img_src'][:56]}")
            _save(cache)
    _save(cache)
    return cache


def pick() -> dict | None:
    import random

    cache = ensure_pool(6)
    if not cache:
        return None
    return random.choice(list(cache.values()))


GIF_CACHE = ROOT / "bili_stickers_gif.json"


def pick_gif() -> dict | None:
    """动态里可以发动图，所以这里直接用原始 GIF（不再抽帧）。"""
    import random

    try:
        cache = json.loads(GIF_CACHE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        cache = {}
    gifs = sorted((p for d in PACK_DIRS if d.exists() for p in d.rglob("*.gif")),
                  key=lambda p: p.stat().st_size)
    if not gifs:
        return None
    # 先挑已经传过的
    ready = [v for v in cache.values() if v.get("img_src")]
    if ready and random.random() < 0.6:
        return random.choice(ready)
    # 传一张新的（挑小的，快一点）
    for p in random.sample(gifs, min(8, len(gifs))):
        key = str(p.relative_to(ROOT))
        if key in cache:
            continue
        if p.stat().st_size > 8 * 1024 * 1024:
            continue
        info = upload(p)
        if info and info["img_src"]:
            info["source"] = key
            cache[key] = info
            GIF_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"  传 GIF {p.name} → {info['img_src'][:56]}")
            return info
    return random.choice(ready) if ready else None


def main(argv: list[str]) -> int:
    if "--list" in argv:
        local = list_local()
        print(f"本地可用（png/jpg，<4MB）：{len(local)} 张")
        for p in local[:8]:
            print("  ", p.relative_to(ROOT))
        return 0
    n = 5
    if "--upload" in argv:
        try:
            n = int(argv[argv.index("--upload") + 1])
        except Exception:  # noqa: BLE001
            pass
    cache = ensure_pool(n)
    print(f"缓存里现在有 {len(cache)} 张")
    for k, v in list(cache.items())[:5]:
        print(f"  {v['img_src'][:70]}  {v['img_width']}x{v['img_height']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
