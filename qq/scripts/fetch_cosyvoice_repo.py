"""下载 CosyVoice 源码（GitHub 直连不通，走 codeload）。"""
from __future__ import annotations

import sys
import urllib.request
import zipfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "qq" / "cosyvoice"
ZIP = DEST / "cosyvoice-main.zip"
URL = "https://codeload.github.com/FunAudioLLM/CosyVoice/zip/refs/heads/main"
UA = {"User-Agent": "Mozilla/5.0"}


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    if not ZIP.exists() or ZIP.stat().st_size < 1_000_000:
        print(f"下载 {URL}")
        req = urllib.request.Request(URL, headers=UA)
        with urllib.request.urlopen(req, timeout=180) as resp, ZIP.open("wb") as f:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
    print(f"zip {ZIP.stat().st_size / 2**20:.1f} MB")
    target = DEST / "repo"
    if target.exists():
        print("repo 已存在")
        return 0
    with zipfile.ZipFile(ZIP) as z:
        names = z.namelist()
        root = names[0].split("/")[0]
        z.extractall(DEST / "_tmp")
    (DEST / "_tmp" / root).rename(target)
    (DEST / "_tmp").rmdir()
    print(f"解压到 {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
