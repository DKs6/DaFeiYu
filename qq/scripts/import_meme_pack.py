"""Install a meme pack zip into meme_manager through its own Web API.

Bypasses the GitHub download entirely: we already have the archive locally, and
the plugin's import endpoint does the proper unpack + registry bookkeeping.

    python scripts/import_meme_pack.py downloads/meme-pack-official-01.zip
"""
from __future__ import annotations

import io
import json
import sys
import zipfile
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:6185"
USER, PASSWORD = "astrbot", "DaFeiYu2026"


def login() -> str:
    r = requests.post(f"{BASE}/api/auth/login", json={"username": USER, "password": PASSWORD}, timeout=15)
    r.raise_for_status()
    payload = r.json().get("data") or r.json()
    return payload.get("token") or payload.get("access_token")


def flatten(src: Path) -> Path:
    """GitHub archive has one top dir; the importer wants manifest.json at root."""
    zf = zipfile.ZipFile(src)
    names = zf.namelist()
    if any(n == "manifest.json" for n in names):
        return src
    tops = {n.split("/")[0] for n in names if "/" in n}
    if len(tops) != 1:
        raise SystemExit(f"unexpected archive layout: {sorted(tops)[:5]}")
    top = tops.pop() + "/"
    out = src.with_name(src.stem + "-flat.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in names:
            if name.endswith("/") or not name.startswith(top):
                continue
            dst.writestr(name[len(top):], zf.read(name))
    print(f"flattened -> {out} ({out.stat().st_size/1048576:.1f} MB)")
    return out


def upload(archive: Path, token: str) -> requests.Response:
    url = f"{BASE}/api/v1/plugins/extensions/meme_manager/packs/import"
    size = archive.stat().st_size
    if size < 120 * 1024 * 1024:
        with archive.open("rb") as fh:
            return requests.post(url, headers={"Authorization": "Bearer " + token},
                                 files={"file": (archive.name, fh, "application/zip")},
                                 data={"overwrite": "true", "set_as_default": "true"},
                                 timeout=600)

    # AstrBot caps request bodies at 128 MB, but skips the check when the request
    # has no Content-Length. Streaming the multipart body makes requests fall back
    # to chunked transfer encoding, which lets the plugin's own (1 GB) limit apply.
    import uuid

    boundary = "----dafeiyu" + uuid.uuid4().hex
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{archive.name}"\r\n'
        f"Content-Type: application/zip\r\n\r\n"
    ).encode()
    for name, value in (("overwrite", "true"), ("set_as_default", "true")):
        head += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n"
                 f"{value}\r\n").encode()
    tail = f"\r\n--{boundary}--\r\n".encode()

    def body():
        yield head
        with archive.open("rb") as fh:
            while chunk := fh.read(1 << 20):
                yield chunk
        yield tail

    return requests.post(url, data=body(), timeout=1800,
                         headers={"Authorization": "Bearer " + token,
                                  "Content-Type": f"multipart/form-data; boundary={boundary}"})


def main(path: str) -> int:
    src = Path(path)
    if not src.is_absolute():
        src = ROOT / src
    archive = flatten(src)
    token = login()
    print(f"uploading {archive.name} ({archive.stat().st_size/1048576:.1f} MB) ...")
    r = upload(archive, token)
    print("HTTP", r.status_code)
    print(r.text[:800])
    return 0 if r.ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
