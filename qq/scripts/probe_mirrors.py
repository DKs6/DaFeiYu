"""Probe mirrors that can deliver GitHub release assets from this machine."""
from __future__ import annotations

import sys
import time
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TARGET = "https://github.com/NapNeko/NapCatQQ/releases/download/v4.18.38/NapCat.Shell.zip"
CANDIDATES = [
    ("direct", TARGET),
    ("ghfast", "https://ghfast.top/" + TARGET),
    ("ghproxy.net", "https://ghproxy.net/" + TARGET),
    ("gh-proxy.com", "https://gh-proxy.com/" + TARGET),
    ("moeyy", "https://github.moeyy.xyz/" + TARGET),
    ("gh.llkk.cc", "https://gh.llkk.cc/" + TARGET),
    ("ghp.ci", "https://ghp.ci/" + TARGET),
]

for name, url in CANDIDATES:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-65535"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read()
            print(f"{name:12s} {r.status} {len(data)/1024:7.1f} KB in {time.time()-t0:5.2f}s  {r.headers.get('Content-Range')}")
    except Exception as exc:  # noqa: BLE001
        print(f"{name:12s} FAIL {type(exc).__name__}: {str(exc)[:90]} after {time.time()-t0:.2f}s")
