"""Parallel ranged downloader for the GitHub proxy (single connection is ~50 KB/s here)."""
from __future__ import annotations

import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MIRROR = "https://gh-proxy.com/"
CHUNK = 2 * 1024 * 1024
WORKERS = 8


def head_size(url: str) -> int:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        cr = r.headers.get("Content-Range") or ""
        if "/" in cr:
            return int(cr.split("/")[-1])
        return int(r.headers.get("Content-Length") or 0)


def fetch_range(url: str, start: int, end: int, attempt: int = 1) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                               "Range": f"bytes={start}-{end}"})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = r.read()
    if len(data) != end - start + 1:
        raise IOError(f"short read {len(data)} != {end-start+1}")
    return data


def main(url: str, out: str) -> int:
    dest = Path(out)
    size = head_size(url)
    print(f"size: {size/1048576:.1f} MB, {WORKERS} workers, chunk {CHUNK/1048576:.0f} MB")
    parts = [(s, min(s + CHUNK - 1, size - 1)) for s in range(0, size, CHUNK)]
    buf: dict[int, bytes] = {}
    lock = threading.Lock()
    done = [0]
    t0 = time.time()

    def work(idx: int, span: tuple[int, int]) -> None:
        for attempt in range(4):
            try:
                blob = fetch_range(url, span[0], span[1])
                break
            except Exception as exc:  # noqa: BLE001
                if attempt == 3:
                    raise
                print(f"\n  retry {idx}: {exc}")
                time.sleep(2 * (attempt + 1))
        with lock:
            buf[idx] = blob
            done[0] += len(blob)
            mb = done[0] / 1048576
            print(f"\r  {mb:6.1f}/{size/1048576:.1f} MB  {mb/max(time.time()-t0,.01):6.2f} MB/s", end="", flush=True)

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        list(pool.map(lambda a: work(*a), enumerate(parts)))
    data = b"".join(buf[i] for i in range(len(parts)))
    assert len(data) == size
    dest.write_bytes(data)
    print(f"\nwrote {dest} ({len(data)/1048576:.1f} MB) in {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
