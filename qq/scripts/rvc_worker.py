"""常驻 RVC 转换进程：模型只加载一次，之后按行吃 JSON 任务。

协议（stdin/stdout 各一行 JSON）：
  输入  {"in": "a.wav", "out": "b.wav", "pitch": 0}
  输出  {"ok": true}  或  {"ok": false, "error": "..."}
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "rvc" / "repo"
WEIGHTS = REPO / "assets" / "weights"
INDEX = next((REPO / "assets" / "indices").glob("fururu32_*.index"), None)
MODEL = "fururu32.pth"


def main() -> int:
    os.chdir(REPO)
    sys.path.insert(0, str(REPO))
    os.environ.setdefault("weight_root", str(WEIGHTS))
    os.environ.setdefault("index_root", str(REPO / "logs"))
    os.environ.setdefault("outside_index_root", str(REPO / "assets" / "indices"))
    os.environ.setdefault("rmvpe_root", str(REPO / "assets" / "rmvpe"))
    # RVC 的 load_audio 需要 PATH 里的 ffmpeg
    os.environ["PATH"] = str(ROOT / "qq" / "bin") + os.pathsep + os.environ.get("PATH", "")
    # 音频解码固定走 ffmpeg（torchaudio 2.9 在 Windows 要 torchcodec，装了会弹 DLL 错误）
    os.environ["RVC_AUDIO_FORCE_CPU"] = "1"
    # 默认用 CPU 跑换声：只养一个 CUDA 上下文，避免主机内存/页面文件被撑爆
    if os.environ.get("RVC_GPU", "0") != "1":
        os.environ["CUDA_VISIBLE_DEVICES"] = ""

    import soundfile as sf
    from configs.config import Config
    from infer.vc.modules import VC

    cfg = Config()
    vc = VC(cfg)
    vc.get_vc(MODEL)
    print(json.dumps({"ready": True, "index": str(INDEX) if INDEX else ""}), flush=True)

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            src, dst = req["in"], req["out"]
            pitch = int(req.get("pitch") or 0)
            info, (sr, audio) = vc.vc_single(
                0, src, pitch, "rmvpe", str(INDEX) if INDEX else None,
                0.75, 0, 1.0, 0.33)
            if audio is None:
                print(json.dumps({"ok": False, "error": str(info)[:1500]}), flush=True)
                continue
            sf.write(dst, audio, sr)
            print(json.dumps({"ok": True}), flush=True)
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"ok": False, "error": str(exc)[:300]}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
