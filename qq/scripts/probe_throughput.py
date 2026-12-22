"""Measure real throughput of GitHub mirrors by pulling 2 MB of NapCat.Shell.zip."""
from __future__ import annotations

import sys
import time
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TARGET = "https://github.com/NapNeko/NapCatQQ/releases/download/v4.18.38/NapCat.Shell.zip"
CANDIDATES = [
    ("gh-proxy.com", "https://gh-proxy.com/" + TARGET),
    ("ghproxy.net", "https://ghproxy.net/" + TARGET),
    ("ghfast.top", "https://ghfast.top/" + TARGET),
    ("gitmirror", "https://hub.gitmirror.com/" + TARGET),
    ("ghdown", "https://ghdown.gh-proxy.com/" + TARGET),
    ("wget.la", "https://wget.la/" + TARGET),
]
WANT = 2 * 1024 * 1024

for name, url in CANDIDATES:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": f"bytes=0-{WANT-1}"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            got = 0
            while got < WANT:
                chunk = r.read(65536)
                if not chunk:
                    break
                got += len(chunk)
            dt = time.time() - t0
            print(f"{name:14s} {got/1048576:4.1f} MB in {dt:5.2f}s = {got/1048576/dt:5.2f} MB/s")
    except Exception as exc:  # noqa: BLE001
        print(f"{name:14s} FAIL {type(exc).__name__}: {str(exc)[:80]} ({time.time()-t0:.1f}s)")
