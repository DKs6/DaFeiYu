"""Probe Chinese university GitHub-release mirrors for NapCat assets."""
from __future__ import annotations

import sys
import time
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TAG = "v4.18.38"
NAME = "NapCat.Shell.zip"
BASES = [
    "https://mirrors.tuna.tsinghua.edu.cn/github-release/NapNeko/NapCatQQ/",
    "https://mirror.nju.edu.cn/github-release/NapNeko/NapCatQQ/",
    "https://mirrors.sjtug.sjtu.edu.cn/github-release/NapNeko/NapCatQQ/",
    "https://mirrors.ustc.edu.cn/github-release/NapNeko/NapCatQQ/",
    "https://mirror.sjtu.edu.cn/github-release/NapNeko/NapCatQQ/",
    "https://mirrors.nju.edu.cn/github-release/NapNeko/NapCatQQ/",
]

for base in BASES:
    t0 = time.time()
    try:
        req = urllib.request.Request(base, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            html = r.read(4000).decode("utf-8", "replace")
        has = TAG in html
        print(f"{base:70s} {r.status} tag_listed={has} ({time.time()-t0:.1f}s)")
        if has:
            # list matching links
            import re
            for m in re.findall(r'href="([^"]+)"', html):
                if "NapCat" in m and "Shell" in m:
                    print("    ", m)
    except Exception as exc:  # noqa: BLE001
        print(f"{base:70s} FAIL {type(exc).__name__}: {str(exc)[:60]} ({time.time()-t0:.1f}s)")

# direct asset probe on the two most likely layouts
for base in BASES[:4]:
    for suffix in (f"{TAG}/{NAME}", f"LatestRelease/{TAG}/{NAME}"):
        url = base + suffix
        t0 = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-524287"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read()
            print(f"{url} -> {r.status} {len(data)/1024:.0f} KB in {time.time()-t0:.1f}s")
        except Exception as exc:  # noqa: BLE001
            print(f"{url} -> FAIL {str(exc)[:50]} ({time.time()-t0:.1f}s)")
