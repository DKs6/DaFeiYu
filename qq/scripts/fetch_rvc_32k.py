"""下载 v2 32k 的预训练 G/D。"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "qq" / "rvc" / "repo" / "assets" / "pretrained_v2"
BASE = "https://hf-mirror.com/lj1995/VoiceConversionWebUI/resolve/main/pretrained_v2/"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ("f0G32k.pth", "f0D32k.pth"):
        dst = OUT / name
        if dst.exists() and dst.stat().st_size > 1_000_000:
            print(f"已存在 {name}")
            continue
        print(f"下载 {name}", flush=True)
        tmp = dst.with_suffix(".part")
        req = urllib.request.Request(BASE + name, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as f:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
        tmp.replace(dst)
        print(f"  {name} {dst.stat().st_size / 2**20:.0f}MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
