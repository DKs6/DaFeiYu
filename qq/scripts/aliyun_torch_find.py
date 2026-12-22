"""在 aliyun 的 pytorch 镜像里找 torch/torchaudio 2.7.1 cu126 cp312 win 的轮子文件名。"""
from __future__ import annotations

import re
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    base = "https://mirrors.aliyun.com/pytorch-wheels/cu126/"
    req = urllib.request.Request(base, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode("utf-8", "replace")
    names = sorted(set(re.findall(r"([\w.+-]+\.whl)", body)))
    for pkg in ("torch", "torchaudio"):
        hits = [n for n in names if n.startswith(pkg + "-2.7.1") and "cp312" in n and "win" in n]
        print(pkg, "->", hits[:3] if hits else "没找到")
    print("总轮子数", len(names))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
