"""Resumable chunked downloader for slow/flaky GitHub proxies.

Each chunk is a separate ranged request with a short timeout and retries, and is
written straight into the .part file at its offset, so a stall costs at most one
chunk and the download can be resumed by re-running the same command.
"""
from __future__ import annotations

import os
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CHUNK = int(os.environ.get("DAFEIYU_CHUNK_KB", "256")) * 1024
WORKERS = int(os.environ.get("DAFEIYU_WORKERS", "6"))
TRIES = 8
TIMEOUT = 25


def head_size(url: str) -> int:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        cr = r.headers.get("Content-Range") or ""
        if "/" in cr:
            return int(cr.split("/")[-1])
        return int(r.headers.get("Content-Length") or 0)


def main(url: str, out: str) -> int:
    dest = Path(out)
    part = dest.with_suffix(dest.suffix + ".part")
    size = head_size(url)
    total = (size + CHUNK - 1) // CHUNK
    print(f"{size/1048576:.1f} MB, {total} chunks of {CHUNK//1024} KB, {WORKERS} workers", flush=True)

    # resume: keep whatever complete prefix we already have
    have = part.stat().st_size if part.exists() else 0
    have = min(have, size)
    fh = open(part, "r+b" if part.exists() else "w+b")
    fh.truncate(size)
    state = {"done": have, "lock": threading.Lock(), "t0": time.time()}

    def work(idx: int) -> None:
        start = idx * CHUNK
        end = min(start + CHUNK, size) - 1
        if start < have and part.exists():
            # already present from a previous run; verify only if it is the tail
            if end < have:
                return
        for attempt in range(TRIES):
            try:
                req = urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0", "Range": f"bytes={start}-{end}"})
                with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                    blob = r.read()
                if len(blob) != end - start + 1:
                    raise IOError(f"short {len(blob)}")
                with state["lock"]:
                    fh.seek(start)
                    fh.write(blob)
                    fh.flush()
                    state["done"] += len(blob)
                    mb = state["done"] / 1048576
                    rate = mb / max(time.time() - state["t0"], .01)
                    print(f"\r  {mb:6.1f}/{size/1048576:.1f} MB  {rate:5.2f} MB/s   ", end="", flush=True)
                return
            except Exception:  # noqa: BLE001
                time.sleep(1.5 * (attempt + 1))
        raise SystemExit(f"chunk {idx} failed after {TRIES} tries")

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        list(pool.map(work, range(total)))
    fh.close()
    part.replace(dest)
    print(f"\nOK {dest} ({dest.stat().st_size/1048576:.1f} MB, {time.time()-state['t0']:.0f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))

