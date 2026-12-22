"""查看 RVC train.py 的参数 + 测试镜像连通性。"""
from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
TRAIN = ROOT / "qq" / "rvc" / "repo" / "train" / "train.py"


def main() -> int:
    src = TRAIN.read_text(encoding="utf-8", errors="replace")
    args = re.findall(r"add_argument\(\s*[\"'](--[\w-]+)", src)
    print(f"train.py 行数 {len(src.splitlines())}，参数 {len(args)} 个：")
    for a in args:
        print(" ", a)
    print("\n镜像连通：")
    for u in ("https://mirrors.nju.edu.cn/pytorch/whl/cu128/",
              "https://mirrors.pku.edu.cn/pypi/simple/",
              "https://hf-mirror.com/lj1995/VoiceConversionWebUI/resolve/main/hubert_base.pt"):
        try:
            req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
            r = urllib.request.urlopen(req, timeout=15)
            size = r.headers.get("Content-Length")
            print(f"  {u[:60]} -> {r.status} {f'{int(size)/2**20:.1f}MB' if size else ''}")
        except Exception as exc:  # noqa: BLE001
            print(f"  {u[:60]} -> FAIL {str(exc)[:50]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
