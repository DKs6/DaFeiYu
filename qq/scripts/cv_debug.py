"""调试 CosyVoice3 前端：看参考音频被切成多少 token / 多少帧。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "cosyvoice" / "repo"
MODEL = ROOT / "qq" / "cosyvoice" / "models" / "CosyVoice3-0.5B"
REF = ROOT / "qq" / "gsvi" / "ref" / "lib" / "manual_ref02.wav"


def main() -> int:
    sys.path.insert(0, str(REPO / "third_party" / "Matcha-TTS"))
    sys.path.insert(0, str(REPO))
    from cosyvoice.cli.cosyvoice import AutoModel

    m = AutoModel(model_dir=str(MODEL))
    tok, tok_len = m.frontend._extract_speech_token(str(REF))
    feat, feat_len = m.frontend._extract_speech_feat(str(REF))
    emb = m.frontend._extract_spk_embedding(str(REF))
    print("token:", tuple(tok.shape), "len:", tok_len.tolist())
    print("feat:", tuple(feat.shape), "len:", feat_len.tolist())
    print("embedding:", tuple(emb.shape))
    print("sample_rate:", m.sample_rate)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
