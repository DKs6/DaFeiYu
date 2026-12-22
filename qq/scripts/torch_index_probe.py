"""找一个能下到 Windows cp312 CUDA 版 torch 的镜像。"""
from __future__ import annotations

import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    urls = [
        "https://download.pytorch.org/whl/cu126/torch/",
        "https://mirrors.aliyun.com/pytorch-wheels/cu126/",
        "https://mirror.sjtu.edu.cn/pytorch-wheels/cu126/",
        "https://mirrors.nju.edu.cn/pytorch/whl/cu126/torch/",
        "https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud/pytorch/",
    ]
    for u in urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                body = r.read().decode("utf-8", "replace")
            hits = [x for x in body.split('"') if "cp312" in x and "win" in x][:2]
            print(f"{u} -> {r.status} len={len(body)} hits={hits}")
        except Exception as exc:  # noqa: BLE001
            print(f"{u} -> FAIL {str(exc)[:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
