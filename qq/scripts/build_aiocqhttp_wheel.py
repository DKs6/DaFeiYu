"""Build a pure-python wheel for aiocqhttp 1.4.4 without invoking a PEP 517 build.

Why: the DSH Windows sandbox denies `chmod`, and Python's `tempfile` calls chmod
when it cleans up build directories, so uv/pip cannot run a source build here.
aiocqhttp is pure Python, so we can assemble a valid wheel by hand and let uv
install that instead of the sdist.
"""
from __future__ import annotations

import io
import hashlib
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SRC_URL = "https://mirrors.aliyun.com/pypi/web/packages/source/a/aiocqhttp/aiocqhttp-1.4.4.tar.gz"
# aliyun simple index gives the canonical path; fall back to pypi files.pythonhosted.org
FALLBACK = "https://files.pythonhosted.org/packages/source/a/aiocqhttp/aiocqhttp-1.4.4.tar.gz"
OUT = ROOT / "wheelhouse"
NAME, VERSION = "aiocqhttp", "1.4.4"


def download() -> bytes:
    for url in (SRC_URL, FALLBACK):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dafeiyu-setup"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if data[:2] == b"\x1f\x8b":
                print(f"downloaded {url} ({len(data)} bytes)")
                return data
            print(f"unexpected body from {url}")
        except Exception as exc:  # noqa: BLE001
            print(f"fail {url}: {exc}")
    raise SystemExit("cannot download aiocqhttp sdist")


def main() -> int:
    data = download()
    tf = tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")
    members = {m.name: m for m in tf.getmembers() if m.isfile()}
    print("sdist files:")
    for n in members:
        print("  ", n)
    prefix = f"{NAME}-{VERSION}/"
    pkg_files = {n[len(prefix):]: tf.extractfile(m).read()
                 for n, m in members.items()
                 if n.startswith(prefix + NAME + "/")}
    pkg_info = tf.extractfile(members[prefix + "PKG-INFO"]).read().decode("utf-8")
    print("PKG-INFO head:\n" + "\n".join(pkg_info.splitlines()[:12]))

    OUT.mkdir(parents=True, exist_ok=True)
    wheel = OUT / f"{NAME}-{VERSION}-py3-none-any.whl"
    dist_info = f"{NAME}-{VERSION}.dist-info"
    record: list[str] = []
    with zipfile.ZipFile(wheel, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel, blob in pkg_files.items():
            zf.writestr(rel, blob)
            record.append(f"{rel},,")
        meta = pkg_info
        zf.writestr(f"{dist_info}/METADATA", meta)
        zf.writestr(f"{dist_info}/WHEEL",
                    "Wheel-Version: 1.0\nGenerator: dafeiyu-manual\n"
                    "Root-Is-Purelib: true\nTag: py3-none-any\n")
        zf.writestr(f"{dist_info}/top_level.txt", NAME + "\n")
        record += [f"{dist_info}/METADATA,,", f"{dist_info}/WHEEL,,",
                   f"{dist_info}/top_level.txt,,", f"{dist_info}/RECORD,,"]
        zf.writestr(f"{dist_info}/RECORD", "\n".join(record) + "\n")
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()[:16]
    print(f"\nwheel: {wheel} ({wheel.stat().st_size} bytes, sha256 {digest}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
