"""下载 Transformers 版 HuBERT（assets/hubert_base 三个文件）。"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "qq" / "rvc" / "repo" / "assets" / "hubert_base"
BASE = "https://hf-mirror.com/lj1995/VoiceConversionWebUI/resolve/main/hubert_base/"

FILES = ("config.json", "preprocessor_config.json", "pytorch_model.bin")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        dst = OUT / name
        if dst.exists() and dst.stat().st_size > 100:
            print(f"已存在 {name} ({dst.stat().st_size / 2**20:.1f}MB)")
            continue
        print(f"下载 {name}", flush=True)
        tmp = dst.with_suffix(dst.suffix + ".part")
        req = urllib.request.Request(BASE + name, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as f:
            total = 0
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                total += len(chunk)
                if total % (50 << 20) == 0:
                    print(f"  {total / 2**20:.0f}MB", flush=True)
        tmp.replace(dst)
        print(f"  完成 {name} ({dst.stat().st_size / 2**20:.1f}MB)")
    print("hubert 就绪")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
