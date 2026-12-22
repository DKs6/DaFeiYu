"""List which resolved dependencies have no wheel on the aliyun PyPI mirror.

Reads the `uv pip install --dry-run` output (dryrun.txt) and checks the simple
index for every package: sdist-only packages are exactly the ones that would
need a PEP 517 build, which this sandbox cannot run (chmod is denied).
"""
from __future__ import annotations

import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
INDEX = "https://mirrors.aliyun.com/pypi/simple/{pkg}/"


def normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def wheels_for(name: str, version: str) -> bool:
    try:
        req = urllib.request.Request(INDEX.format(pkg=name), headers={"User-Agent": "dafeiyu-setup"})
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        print(f"  ! {name}: {exc}")
        return True
    pat = re.compile(re.escape(f"{name.replace('-', '_')}-{version}-") + r"[^\"]*\.whl")
    if pat.search(html):
        return True
    # some projects use dots or a different normalisation in the file name
    loose = re.compile(re.escape(version) + r"[^\"]*\.whl")
    return bool(loose.search(html))


def main() -> int:
    text = (ROOT / "dryrun.txt").read_text(encoding="utf-8", errors="replace")
    pairs = re.findall(r"^ \+ ([A-Za-z0-9_.-]+)==(\S+)$", text, re.M)
    print(f"{len(pairs)} pinned packages")
    missing = []
    with ThreadPoolExecutor(max_workers=16) as pool:
        futures = {pool.submit(wheels_for, normalise(n), v): (n, v) for n, v in pairs}
        for fut, (n, v) in futures.items():
            if not fut.result():
                missing.append((n, v))
    print("\nsdist-only (need a hand-built wheel):")
    for n, v in missing:
        print(f"  {n}=={v}")
    if not missing:
        print("  none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
