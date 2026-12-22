"""下载并解压 RVC WebUI 源码（git 走不通，用 zip）。"""
from __future__ import annotations

import sys
import urllib.request
import zipfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]          # DaFeiYu
RVC = ROOT / "qq" / "rvc"
ZIP = RVC / "rvc-main.zip"
URL = ("https://codeload.github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/"
       "zip/refs/heads/main")
UA = {"User-Agent": "Mozilla/5.0"}


def main() -> int:
    RVC.mkdir(parents=True, exist_ok=True)
    if not ZIP.exists() or ZIP.stat().st_size < 1_000_000:
        print(f"下载 {URL}")
        req = urllib.request.Request(URL, headers=UA)
        with urllib.request.urlopen(req, timeout=120) as resp, ZIP.open("wb") as f:
            total = 0
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                total += len(chunk)
                if total % (10 << 20) == 0:
                    print(f"  {total / 2**20:.0f} MB", flush=True)
    print(f"zip 大小 {ZIP.stat().st_size / 2**20:.1f} MB")
    target = RVC / "repo"
    if target.exists():
        print("repo 已存在，跳过解压")
        return 0
    with zipfile.ZipFile(ZIP) as z:
        names = z.namelist()
        root = names[0].split("/")[0]
        z.extractall(RVC / "_tmp_extract")
    src = RVC / "_tmp_extract" / root
    src.rename(target)
    (RVC / "_tmp_extract").rmdir()
    print(f"解压到 {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
