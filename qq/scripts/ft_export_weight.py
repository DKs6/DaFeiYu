"""Convert the trained generator checkpoint into a deployable SoVITS weight."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import torch

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT / "gsvi" / "GPT-SoVITS-main"
sys.path.insert(0, str(REPO / "GPT_SoVITS"))

from process_ckpt import my_save2  # noqa: E402

CKPT = REPO / "logs" / "fururu" / "logs_s2_v4_lora_32" / "G_233333333333.pth"
CFG = REPO / "logs" / "fururu" / "train_s2.json"
OUT = REPO / "SoVITS_weights_v4" / "fururu_e8.pth"


def main() -> int:
    if not CKPT.exists():
        print("缺 checkpoint:", CKPT)
        return 1
    opt = torch.load(str(CKPT), map_location="cpu", weights_only=False)
    weight = opt["weight"] if isinstance(opt, dict) and "weight" in opt else opt
    cfg = json.loads(CFG.read_text(encoding="utf-8"))

    payload = {
        "weight": {k.replace("module.", ""): v for k, v in dict(weight).items()},
        "config": cfg["model"],
        "info": f"fururu v4 lora32 e8",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    my_save2(payload, str(OUT), "v4")
    size = OUT.stat().st_size / 1e6
    print(f"已生成 {OUT.name}（{size:.0f} MB，{len(payload['weight'])} 个张量）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
