"""Probe variants of the B站 image upload endpoint to find the working parameter set."""
from __future__ import annotations

import json
import uuid
import urllib.request
from pathlib import Path

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402

IMG = next((QQ_ROOT / "astrbot" / "data" / "plugin_data" / "meme_manager" / "packs"
            / "blue-fat-fish-meme-pack" / "previews").glob("cover.jpg"))


def post(url: str, fields: dict[str, str], path: Path, file_field: str) -> dict:
    boundary = "----bili" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{path.name}\"\r\n"
        f"Content-Type: image/jpeg\r\n\r\n".encode())
    parts.append(path.read_bytes())
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    body = b"".join(parts)
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "User-Agent": bili_api.UA, "Referer": "https://www.bilibili.com/",
        "Cookie": bili_api._cookie_header(),
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    })
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=60) as resp:
        return json.load(resp)


def main() -> int:
    csrf = bili_api.cookies()["bili_jct"]
    base = "https://api.bilibili.com/x/dynamic/feed/draw/upload_bfs"
    cases = [
        ("query biz/category", f"{base}?biz=draw&category=daily&csrf={csrf}", {}, "file"),
        ("form biz/category", base, {"biz": "draw", "category": "daily", "csrf": csrf}, "file"),
        ("file_up field", f"{base}?biz=draw&category=daily", {"csrf": csrf}, "file_up"),
        ("no csrf", f"{base}?biz=draw&category=daily", {}, "file"),
    ]
    for name, url, fields, ff in cases:
        try:
            r = post(url, fields, IMG, ff)
            print(f"{name:22s} → code={r.get('code')} msg={str(r.get('message'))[:40]} "
                  f"url={str(((r.get('data') or {}).get('image_url')))[:50]}")
        except Exception as exc:  # noqa: BLE001
            print(f"{name:22s} → EXC {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
