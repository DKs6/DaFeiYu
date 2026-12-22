"""在多个国内镜像里找 torch 2.7.1+cu126 cp312 win 轮子。"""
from __future__ import annotations

import re
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASES = [
    "https://mirrors.bfsu.edu.cn/pytorch-wheels/cu126/",
    "https://mirrors.ustc.edu.cn/pytorch-wheels/cu126/",
    "https://mirror.nju.edu.cn/pytorch-wheels/cu126/",
    "https://mirrors.aliyun.com/pytorch-wheels/cu126/torch/",
    "https://mirrors.aliyun.com/pytorch-wheels/cu126/torchaudio/",
    "https://mirrors.cloud.tencent.com/pytorch-wheels/cu126/",
]


def main() -> int:
    for base in BASES:
        try:
            req = urllib.request.Request(base, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                body = r.read().decode("utf-8", "replace")
            names = sorted(set(re.findall(r"([\w.+-]+\.whl)", body)))
            hits = [n for n in names if n.startswith("torch-") and "cu126" in n and "cp312" in n]
            print(f"{base}\n  状态 {r.status} 条目 {len(names)} torch 命中 {hits[:2]}")
        except Exception as exc:  # noqa: BLE001
            print(f"{base}\n  FAIL {str(exc)[:80]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
