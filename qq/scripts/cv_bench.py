"""测 CosyVoice3 持久加载后的每句耗时（判断要不要做成常驻服务）。"""
from __future__ import annotations

import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "cosyvoice" / "repo"
MODEL = ROOT / "qq" / "cosyvoice" / "models" / "CosyVoice3-0.5B"
REF = ROOT / "qq" / "gsvi" / "ref" / "lib" / "manual_ref02.wav"
PREFIX = "You are a helpful assistant.<|endofprompt|>"
TEXTS = [
    "今天天气不错。",
    "我们去机房看看那条鱼吧。",
    "哦，那你可真厉害。",
]


def main() -> int:
    sys.path.insert(0, str(REPO / "third_party" / "Matcha-TTS"))
    sys.path.insert(0, str(REPO))
    import soundfile as sf
    from cosyvoice.cli.cosyvoice import AutoModel

    t0 = time.time()
    m = AutoModel(model_dir=str(MODEL))
    print(f"加载 {time.time() - t0:.1f}s")
    for i, text in enumerate(TEXTS, 1):
        t = time.time()
        chunks = [j["tts_speech"] for j in m.inference_zero_shot(
            text, PREFIX + "走吧，我们还有一整个战场都在等着呢。", str(REF), stream=False)]
        audio = chunks[0]
        dt = time.time() - t
        dur = audio.shape[-1] / m.sample_rate
        out = ROOT / "qq" / "cosyvoice" / "tmp" / f"bench{i}.wav"
        sf.write(str(out), audio.squeeze(0).float().cpu().numpy(), m.sample_rate)
        print(f"[{i}] {text} -> {dur:.2f}s 音频，耗时 {dt:.1f}s（RTF {dt / dur:.2f}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
