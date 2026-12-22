"""看 CosyVoice3 的文本 token 化是否正常。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "cosyvoice" / "repo"
MODEL = ROOT / "qq" / "cosyvoice" / "models" / "CosyVoice3-0.5B"


def main() -> int:
    sys.path.insert(0, str(REPO / "third_party" / "Matcha-TTS"))
    sys.path.insert(0, str(REPO))
    from cosyvoice.cli.cosyvoice import AutoModel

    m = AutoModel(model_dir=str(MODEL))
    text = "今天天气不错，我们去机房看看那条鱼吧。"
    norm = m.frontend.text_normalize(text, split=True, text_frontend=True)
    print("normalize:", norm)
    for seg in norm:
        tok, ln = m.frontend._extract_text_token(seg)
        print("  seg:", seg[:20], "-> tokens:", tuple(tok.shape), ln.tolist())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
