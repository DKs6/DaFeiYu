"""测 CosyVoice3 到底会不会“自己带语气”：
  1) 同一句话：不给指令 vs 给嘲讽指令，比音高/能量起伏
  2) 同一串字：问号 vs 句号，不给指令，看语调是否不同
"""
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
OUT = ROOT / "qq" / "cosyvoice" / "tmp"
PREFIX = "You are a helpful assistant.<|endofprompt|>"
REF_TEXT = "走吧，我们还有一整个战场都在等着呢。"

CASES = [
    ("A_无指令_陈述", "哦，那你可真厉害。", ""),
    ("B_嘲讽指令", "哦，那你可真厉害。", "用略带嘲讽、语速放慢的语气说"),
    ("C_无指令_疑问", "你今天去哪儿了？", ""),
    ("D_无指令_陈述同字", "你今天去哪儿了。", ""),
]


def main() -> int:
    sys.path.insert(0, str(REPO / "third_party" / "Matcha-TTS"))
    sys.path.insert(0, str(REPO))
    import librosa
    import numpy as np
    import soundfile as sf
    from cosyvoice.cli.cosyvoice import AutoModel

    t0 = time.time()
    m = AutoModel(model_dir=str(MODEL))
    print(f"加载 {time.time() - t0:.0f}s")
    # 热身（第一次会吐废音）
    list(m.inference_zero_shot("你好。", PREFIX + REF_TEXT, str(REF), stream=False))

    peaks = None
    rows = []
    for name, text, instruct in CASES:
        t = time.time()
        if instruct:
            gen = m.inference_instruct2(text, PREFIX + instruct, str(REF), stream=False)
        else:
            gen = m.inference_zero_shot(text, PREFIX + REF_TEXT, str(REF), stream=False)
        chunks = [j["tts_speech"] for j in gen]
        import torch

        audio = torch.cat(chunks, dim=1) if len(chunks) > 1 else chunks[0]
        y = audio.squeeze(0).float().cpu().numpy()
        path = OUT / f"auto_{name}.wav"
        sf.write(str(path), y, m.sample_rate)

        # 音高/能量统计
        f0, _, _ = librosa.pyin(y, fmin=80, fmax=600, sr=m.sample_rate)
        f0v = f0[~np.isnan(f0)]
        rms = librosa.feature.rms(y=y)[0]
        dur = len(y) / m.sample_rate
        rows.append({
            "case": name,
            "dur": dur,
            "f0_mean": float(np.mean(f0v)) if len(f0v) else 0,
            "f0_std": float(np.std(f0v)) if len(f0v) else 0,
            "f0_range": float(np.percentile(f0v, 95) - np.percentile(f0v, 5)) if len(f0v) else 0,
            "rms_std": float(np.std(rms)),
            "sec": time.time() - t,
        })
        print(f"{name}: {dur:.2f}s 耗时 {time.time() - t:.0f}s")

    print("\n指标\t时长\t基频均值\t基频波动\t基频跨度\t能量波动")
    for r in rows:
        print(f"{r['case']}\t{r['dur']:.2f}s\t{r['f0_mean']:.0f}Hz\t{r['f0_std']:.1f}\t"
              f"{r['f0_range']:.0f}Hz\t{r['rms_std']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
