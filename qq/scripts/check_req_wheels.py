"""List requirements that have no cp310-win / pure-python wheel on PyPI.

    python scripts/check_req_wheels.py gsvi/req-clean.txt
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def parse(line: str) -> tuple[str, str] | None:
    line = line.split("#")[0].strip()
    if not line or line.startswith("-"):
        return None
    m = re.match(r"([A-Za-z0-9_.\-]+)\s*(?:\[[^\]]*\])?\s*(?:[<>=!~]=?)?\s*([0-9][^;,\s]*)", line)
    if not m:
        return None
    return m.group(1), m.group(2)


def has_win_wheel(pkg: str, ver: str) -> str:
    try:
        url = f"https://pypi.org/pypi/{pkg}/{ver}/json" if ver else f"https://pypi.org/pypi/{pkg}/json"
        data = json.load(urllib.request.urlopen(url, timeout=30))
        files = [u["filename"] for u in data["urls"]]
    except Exception:  # noqa: BLE001
        return "?"
    if any("cp310" in f and "win_amd64" in f for f in files):
        return "ok"
    if any(f.endswith("-py3-none-any.whl") or "py2.py3-none-any" in f for f in files):
        return "ok"
    return "NO " + ",".join(files[:2])


def main(path: str) -> int:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    reqs = [r for r in (parse(l) for l in lines) if r]
    print(f"{len(reqs)} pins")
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(lambda r: (r, has_win_wheel(*r)), reqs))
    bad = [(r, s) for r, s in results if s != "ok"]
    for (pkg, ver), status in bad:
        print(f"  {pkg}=={ver}: {status}")
    print(f"{len(bad)} without a usable wheel")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
