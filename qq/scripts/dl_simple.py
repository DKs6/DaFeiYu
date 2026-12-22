"""Sequential single-connection download (safer than chunked for big model files).

    python scripts/dl_simple.py <url> <dest>
"""
from __future__ import annotations

import sys
import time
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(url: str, dest: str) -> int:
    out = Path(dest)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    start = time.time()
    with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as fh:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            block = resp.read(1024 * 1024)
            if not block:
                break
            fh.write(block)
            done += len(block)
            if total and done % (64 * 1024 * 1024) < 1024 * 1024:
                pct = done * 100 / total
                print(f"  {done/1048576:.0f}/{total/1048576:.0f} MB ({pct:.0f}%)", flush=True)
    tmp.replace(out)
    size = out.stat().st_size
    print(f"OK {out} ({size/1048576:.1f} MB, {time.time()-start:.0f}s)")
    return 0 if size else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
