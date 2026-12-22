"""看 CosyVoice3 模型卡怎么说（要不要 llm.rl.pt / spk2info.pt）。"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "qq" / "cosyvoice" / "tmp" / "modelcard.md"
URL = ("https://www.modelscope.cn/api/v1/models/FunAudioLLM/Fun-CosyVoice3-0.5B-2512"
       "/repo?Revision=master&FilePath=README.md")


def main() -> int:
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    text = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print("长度", len(text))
    for line in text.splitlines():
        if any(k in line for k in ("rl.pt", "spk2info", "llm.pt", "AutoModel", "inference_",
                                   "pip install", "python ")):
            print(line.strip()[:140])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
