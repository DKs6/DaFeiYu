"""从 hf-mirror 下载 RVC 需要的预训练模型。

目标目录（RVC 默认结构）：
  qq/rvc/repo/assets/hubert/hubert_base.pt
  qq/rvc/repo/assets/rmvpe/rmvpe.pt
  qq/rvc/repo/assets/pretrained_v2/f0G40k.pth
  qq/rvc/repo/assets/pretrained_v2/f0D40k.pth
"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "rvc" / "repo"
BASE = "https://hf-mirror.com/lj1995/VoiceConversionWebUI/resolve/main/"

FILES = {
    "hubert_base.pt": "assets/hubert/hubert_base.pt",
    "rmvpe.pt": "assets/rmvpe/rmvpe.pt",
    "pretrained_v2/f0G40k.pth": "assets/pretrained_v2/f0G40k.pth",
    "pretrained_v2/f0D40k.pth": "assets/pretrained_v2/f0D40k.pth",
}
UA = {"User-Agent": "Mozilla/5.0"}


def fetch(remote: str, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size > 1_000_000:
        print(f"  已存在 {dst.name} ({dst.stat().st_size / 2**20:.0f}MB)")
        return
    tmp = dst.with_suffix(dst.suffix + ".part")
    req = urllib.request.Request(BASE + remote, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as f:
        total = 0
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            total += len(chunk)
            if total % (20 << 20) == 0:
                print(f"    {dst.name} {total / 2**20:.0f}MB", flush=True)
    tmp.replace(dst)
    print(f"  完成 {dst.name} ({dst.stat().st_size / 2**20:.0f}MB)")


def main() -> int:
    for remote, rel in FILES.items():
        try:
            fetch(remote, REPO / rel)
        except Exception as exc:  # noqa: BLE001
            print(f"  失败 {remote}: {exc}")
            return 2
    print("全部就绪")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
