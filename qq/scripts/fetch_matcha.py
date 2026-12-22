"""下载 Matcha-TTS（CosyVoice 的 flow decoder 依赖，git 子模块拿不到）。"""
from __future__ import annotations

import sys
import urllib.request
import zipfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "qq" / "cosyvoice" / "repo" / "third_party"
ZIP = DEST / "matcha.zip"
URL = "https://codeload.github.com/shivammehta25/Matcha-TTS/zip/refs/heads/main"


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    if not ZIP.exists() or ZIP.stat().st_size < 100_000:
        print("下载 Matcha-TTS")
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as resp, ZIP.open("wb") as f:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
    print(f"zip {ZIP.stat().st_size / 2**20:.1f} MB")
    target = DEST / "Matcha-TTS"
    if target.exists() and any(target.iterdir()):
        print("已经解压过")
        return 0
    with zipfile.ZipFile(ZIP) as z:
        root = z.namelist()[0].split("/")[0]
        z.extractall(DEST / "_tmp")
    src = DEST / "_tmp" / root
    for item in src.iterdir():
        item.rename(target / item.name)
    (DEST / "_tmp").rmdir()
    print("完成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
