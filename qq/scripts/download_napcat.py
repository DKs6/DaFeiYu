"""Download NapCat assets through gh-proxy.com (direct GitHub is blocked here)."""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MIRROR = "https://gh-proxy.com/"
TAG = "v4.18.38"
ASSETS = {
    "NapCat.Shell.zip": 34.2,
    "NapCat.Shell.Windows.OneKey.zip": 0.9,
}


def main() -> int:
    out = Path(__file__).resolve().parent.parent / "downloads"
    out.mkdir(parents=True, exist_ok=True)
    for name, mb in ASSETS.items():
        dest = out / name
        if dest.exists() and dest.stat().st_size > mb * 1048576 * 0.9:
            print(f"skip {name} (already {dest.stat().st_size/1048576:.1f} MB)")
            continue
        url = f"{MIRROR}https://github.com/NapNeko/NapCatQQ/releases/download/{TAG}/{name}"
        print(f"GET {url}")
        tmp = dest.with_suffix(".part")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as fh:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                fh.write(chunk)
                done += len(chunk)
                if total:
                    print(f"\r  {done/1048576:6.1f}/{total/1048576:.1f} MB ({100*done/total:5.1f}%)", end="", flush=True)
        tmp.replace(dest)
        print(f"\n  -> {dest} {dest.stat().st_size/1048576:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
