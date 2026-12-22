"""Populate `wheelhouse/` with wheels for dependencies that are sdist-only.

Two paths:
  1. a wheel exists somewhere      -> download that wheel (aliyun first, then PyPI)
  2. sdist only                     -> assemble a pure-python wheel by hand

Path 2 exists because the DSH Windows sandbox denies `chmod`, and Python's
`tempfile` chmods its build directories on cleanup, so PEP 517 builds abort.
The packages handled here (aiocqhttp, jieba, certifi) are pure Python.

Usage:  python -u scripts/vendor_wheels.py aiocqhttp==1.4.4 jieba==0.42.1
"""
from __future__ import annotations

import html as htmllib
import io
import json
import re
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urljoin

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "wheelhouse"
ALIYUN = "https://mirrors.aliyun.com/pypi/simple/{pkg}/"
SKIP_DIRS = {"tests", "test", "docs", "doc", "examples", "example", "build", "dist", ".github"}


def fetch(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "dafeiyu-setup"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def mirror_files(pkg: str) -> list[tuple[str, str]]:
    """[(filename, url)] from the aliyun simple index."""
    try:
        page = fetch(ALIYUN.format(pkg=pkg), timeout=30).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        print(f"  aliyun index failed: {exc}")
        return []
    base = ALIYUN.format(pkg=pkg)
    out = []
    for href in re.findall(r'href="([^"]+)"', page):
        url = urljoin(base, htmllib.unescape(href).split("#")[0])
        name = url.rsplit("/", 1)[-1]
        out.append((name, url))
    return out


def pypi_json(pkg: str, ver: str) -> dict:
    return json.loads(fetch(f"https://pypi.org/pypi/{pkg}/{ver}/json", timeout=60))


def dist_name(pkg: str) -> str:
    return pkg.lower().replace("-", "_")


def norm(s: str) -> str:
    return re.sub(r"[-_.]+", "-", s).lower()


def main(argv: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for spec in argv:
        pkg, _, ver = spec.partition("==")
        print(f"[{pkg} {ver}]")
        if list(OUT.glob(f"{dist_name(pkg)}-{ver}-*.whl")):
            print("  already vendored")
            continue
        files = mirror_files(pkg)
        wheels = [(n, u) for n, u in files if n.endswith(".whl") and norm(n).startswith(norm(dist_name(pkg)) + "-" + ver)]
        sdists = [(n, u) for n, u in files if n.endswith((".tar.gz", ".zip")) and ver in n]
        if wheels:
            name, url = wheels[0]
            print(f"  wheel {name}")
            (OUT / name).write_bytes(fetch(url, timeout=300))
            continue
        if not sdists:
            print("  not on aliyun; querying PyPI")
            data = pypi_json(pkg, ver)
            wheels = [(u["filename"], u["url"]) for u in data["urls"] if u["packagetype"] == "bdist_wheel"]
            if wheels:
                print(f"  wheel {wheels[0][0]} (from PyPI)")
                (OUT / wheels[0][0]).write_bytes(fetch(wheels[0][1], timeout=300))
                continue
            sdists = [(u["filename"], u["url"]) for u in data["urls"] if u["packagetype"] == "sdist"]
        if not sdists:
            raise SystemExit(f"{pkg}=={ver}: nothing downloadable")
        name, url = sdists[0]
        print(f"  sdist {name} from {url.split('/')[2]}")
        blob = fetch(url, timeout=300)
        build_from_sdist(pkg, ver, blob)
    print("\nwheelhouse:")
    for w in sorted(OUT.glob("*.whl")):
        print(f"  {w.name}  {w.stat().st_size/1024:.0f} KB")
    return 0


def build_from_sdist(pkg: str, ver: str, blob: bytes) -> None:
    tf = tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz")
    files = {m.name: m for m in tf.getmembers() if m.isfile()}
    root = next(iter(files)).split("/")[0] + "/"
    rel = {n[len(root):]: n for n in files}

    pkg_info = next((n for n in rel if n.upper() == "PKG-INFO"), None)
    if not pkg_info:
        raise SystemExit(f"{pkg}: PKG-INFO not found")
    metadata = tf.extractfile(files[rel[pkg_info]]).read().decode("utf-8")

    tops: list[str] = []
    egg_top = next((n for n in rel if n.endswith(".egg-info/top_level.txt")), None)
    if egg_top:
        tops = [l.strip() for l in tf.extractfile(files[rel[egg_top]]).read().decode("utf-8").splitlines() if l.strip()]
    if not tops:
        for name in rel:
            head = name.split("/")[0]
            if head in SKIP_DIRS or head.endswith(".egg-info") or not head:
                continue
            if f"{head}/__init__.py" in rel and head not in tops:
                tops.append(head)
            elif name == f"{dist_name(pkg)}.py" and head not in tops:
                tops.append(head)
    print(f"  top-level: {tops}")
    if not tops:
        raise SystemExit(f"{pkg}: cannot determine top-level packages")

    name_ver = f"{dist_name(pkg)}-{ver}"
    dist_info = f"{name_ver}.dist-info"
    wheel = OUT / f"{name_ver}-py3-none-any.whl"
    record: list[str] = []
    with zipfile.ZipFile(wheel, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, member in files.items():
            if not name.startswith(root):
                continue
            inner = name[len(root):]
            if not any(inner == t or inner.startswith(t + "/") for t in tops):
                continue
            zf.writestr(inner, tf.extractfile(member).read())
            record.append(f"{inner},,")
        zf.writestr(f"{dist_info}/METADATA", metadata)
        zf.writestr(f"{dist_info}/WHEEL",
                    "Wheel-Version: 1.0\nGenerator: dafeiyu-manual\n"
                    "Root-Is-Purelib: true\nTag: py3-none-any\n")
        zf.writestr(f"{dist_info}/top_level.txt", "\n".join(tops) + "\n")
        record += [f"{dist_info}/METADATA,,", f"{dist_info}/WHEEL,,",
                   f"{dist_info}/top_level.txt,,", f"{dist_info}/RECORD,,"]
        zf.writestr(f"{dist_info}/RECORD", "\n".join(record) + "\n")
    print(f"  built {wheel.name} ({wheel.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

