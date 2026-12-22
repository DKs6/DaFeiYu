"""看 CosyVoice2-0.5B 仓库里有哪些文件（走 hf-mirror）。"""
from __future__ import annotations

import json
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    u = "https://hf-mirror.com/api/models/FunAudioLLM/CosyVoice2-0.5B"
    data = json.loads(urllib.request.urlopen(
        urllib.request.Request(u, headers={"User-Agent": "M"}), timeout=30).read())
    names = [s["rfilename"] for s in data.get("siblings", [])]
    print("文件数", len(names))
    for n in names:
        print(" ", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
