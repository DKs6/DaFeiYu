"""验证：同一个进程里先加载 CosyVoice，再跑 RVC 换声，会不会冲突。"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
CV_REPO = ROOT / "qq" / "cosyvoice" / "repo"
CV_MODEL = ROOT / "qq" / "cosyvoice" / "models" / "CosyVoice3-0.5B"
REF = ROOT / "qq" / "gsvi" / "ref" / "lib" / "manual_ref02.wav"
RVC_REPO = ROOT / "qq" / "rvc" / "repo"
PREFIX = "You are a helpful assistant.<|endofprompt|>"
REF_TEXT = "走吧，我们还有一整个战场都在等着呢。"
SRC = ROOT / "qq" / "cosyvoice" / "tmp" / "cv-test.wav"
OUT = ROOT / "qq" / "cosyvoice" / "tmp" / "merged-out.wav"


def main() -> int:
    sys.path.insert(0, str(CV_REPO / "third_party" / "Matcha-TTS"))
    sys.path.insert(0, str(CV_REPO))
    t0 = time.time()
    from cosyvoice.cli.cosyvoice import AutoModel

    m = AutoModel(model_dir=str(CV_MODEL))
    list(m.inference_zero_shot("你好呀。", PREFIX + REF_TEXT, str(REF), stream=False))
    print(f"CosyVoice 就绪 {time.time() - t0:.0f}s", flush=True)

    # 再把 RVC 塞进同一个进程
    os.chdir(RVC_REPO)
    sys.path.insert(0, str(RVC_REPO))
    os.environ["weight_root"] = str(RVC_REPO / "assets" / "weights")
    os.environ["index_root"] = str(RVC_REPO / "logs")
    os.environ["outside_index_root"] = str(RVC_REPO / "assets" / "indices")
    os.environ["rmvpe_root"] = str(RVC_REPO / "assets" / "rmvpe")
    os.environ["RVC_AUDIO_FORCE_CPU"] = "1"
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    import soundfile as sf
    from configs.config import Config
    from infer.vc.modules import VC

    print("导入 RVC OK", flush=True)
    vc = VC(Config())
    vc.get_vc("fururu32.pth")
    print("RVC 模型加载 OK", flush=True)
    idx = next((RVC_REPO / "assets" / "indices").glob("fururu32_*.index"), None)
    info, (sr, audio) = vc.vc_single(0, str(SRC), 0, "rmvpe", str(idx), 0.75, 0, 1.0, 0.33)
    if audio is None:
        print("换声失败:", str(info)[:800])
        return 2
    sf.write(str(OUT), audio, sr)
    print(f"换声 OK {OUT} {len(audio) / sr:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
