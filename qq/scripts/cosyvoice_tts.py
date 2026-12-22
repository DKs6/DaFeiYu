"""用 Fun-CosyVoice3 合成一句话（可选情绪指令）。

用法：
  python qq/scripts/cosyvoice_tts.py "文本" 输出.wav
  python qq/scripts/cosyvoice_tts.py "文本" 输出.wav --instruct "用冷淡、有点不耐烦的语气"
  python qq/scripts/cosyvoice_tts.py "文本" 输出.wav --ref 某个参考.wav --ref-text "参考文本"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
CV = ROOT / "qq" / "cosyvoice"
REPO = CV / "repo"
MODEL = CV / "models" / "CosyVoice3-0.5B"
REF_DIR = ROOT / "qq" / "voice_refs" / "lib"
DEFAULT_REF = "manual_ref02.wav"
DEFAULT_REF_TEXT = "走吧，我们还有一整个战场都在等着呢。"
# CosyVoice3 要求提示语带这个前缀，否则模型会立刻结束（只出 3 帧）
PREFIX = "You are a helpful assistant.<|endofprompt|>"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("out")
    ap.add_argument("--instruct", default="")
    ap.add_argument("--ref", default=str(REF_DIR / DEFAULT_REF))
    ap.add_argument("--ref-text", default=DEFAULT_REF_TEXT)
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--fp16", action="store_true")
    args = ap.parse_args(argv)

    sys.path.insert(0, str(REPO / "third_party" / "Matcha-TTS"))
    sys.path.insert(0, str(REPO))
    import torch
    import torchaudio
    from cosyvoice.cli.cosyvoice import AutoModel

    if not MODEL.exists():
        print(f"模型不存在：{MODEL}")
        return 2
    m = AutoModel(model_dir=str(MODEL), fp16=args.fp16)
    ref = Path(args.ref)
    if not ref.exists():
        print(f"参考音频不存在：{ref}")
        return 2

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if args.instruct:
        gen = m.inference_instruct2(args.text, PREFIX + args.instruct, str(ref),
                                    stream=False, speed=args.speed)
    else:
        gen = m.inference_zero_shot(args.text, PREFIX + args.ref_text, str(ref),
                                    stream=False, speed=args.speed)
    chunks = [j["tts_speech"] for j in gen]
    if not chunks:
        print("没有生成音频")
        return 3
    audio = torch.cat(chunks, dim=1) if len(chunks) > 1 else chunks[0]
    # 不用 torchaudio.save：torchaudio 2.9 在 Windows 上要 torchcodec 才能存
    import soundfile as sf

    sf.write(str(out_path), audio.squeeze(0).float().cpu().numpy(), m.sample_rate)
    print(f"OK {out_path} {audio.shape[-1] / m.sample_rate:.2f}s @ {m.sample_rate}Hz")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
