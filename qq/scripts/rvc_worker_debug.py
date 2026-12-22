"""复现 RVC worker 的导入/首次推理错误，打印完整堆栈。"""
from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "rvc" / "repo"


def main() -> int:
    os.chdir(REPO)
    sys.path.insert(0, str(REPO))
    os.environ["weight_root"] = str(REPO / "assets" / "weights")
    os.environ["index_root"] = str(REPO / "logs")
    os.environ["outside_index_root"] = str(REPO / "assets" / "indices")
    os.environ["rmvpe_root"] = str(REPO / "assets" / "rmvpe")
    try:
        from configs.config import Config
        from infer.vc.modules import VC

        print("导入 OK")
        cfg = Config()
        vc = VC(cfg)
        vc.get_vc("fururu32.pth")
        print("模型加载 OK")
        wav = ROOT / "qq" / "cosyvoice" / "tmp" / "cv-test.wav"
        info, (sr, audio) = vc.vc_single(0, str(wav), 0, "rmvpe",
                                         str(next((REPO / "assets" / "indices").glob("fururu32_*.index"))),
                                         0.75, 0, 1.0, 0.33)
        print("转换:", sr, None if audio is None else audio.shape)
        if audio is None:
            print(str(info)[:2000])
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
