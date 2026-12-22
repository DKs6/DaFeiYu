"""Tiny downloader / API probe that uses Python's OpenSSL stack.

The Windows Schannel stack is unusable inside the DSH sandbox (SEC_E_NO_CREDENTIALS),
so every network access for the QQ bot deployment goes through this file.

Usage:
    python fetch.py api <url> [outfile]
    python fetch.py get <url> <outfile> [expected_mb]
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DaFeiYu-Setup/1.0"


def _open(url: str, timeout: int = 60):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    return urllib.request.urlopen(req, timeout=timeout)


def api(url: str) -> None:
    with _open(url) as r:
        data = json.load(r)
    print(json.dumps(data, ensure_ascii=False)[:200000])


def get(url: str, out: str, expected_mb: float = 0) -> None:
    dest = Path(out)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    t0 = time.time()
    with _open(url, timeout=120) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        last = 0.0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            now = time.time()
            if now - last > 2:
                last = now
                mb = done / 1048576
                speed = mb / max(now - t0, 0.01)
                pct = f"{100 * done / total:5.1f}%" if total else "  ?  "
                print(f"\r{mb:8.1f} MB {pct} {speed:6.2f} MB/s", end="", flush=True)
    tmp.replace(dest)
    mb = dest.stat().st_size / 1048576
    print(f"\nOK {dest} {mb:.1f} MB in {time.time() - t0:.1f}s")
    if expected_mb and mb < expected_mb * 0.9:
        raise SystemExit(f"size mismatch: got {mb:.1f} MB, expected ~{expected_mb} MB")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "api":
        api(sys.argv[2])
    elif cmd == "get":
        get(sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 0)
    else:
        raise SystemExit(__doc__)
