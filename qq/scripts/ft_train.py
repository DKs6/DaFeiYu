"""Build the v4 LoRA training config and launch GPT-SoVITS fine-tuning."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT / "gsvi" / "GPT-SoVITS-main"
PY = ROOT / "gsvi" / ".venv" / "Scripts" / "python.exe"
EXP = "fururu"
LOGS = REPO / "logs" / EXP
S2G = REPO / "GPT_SoVITS" / "pretrained_models" / "gsv-v4-pretrained" / "s2Gv4.pth"
S2D = REPO / "GPT_SoVITS" / "pretrained_models" / "gsv-v2final-pretrained" / "s2D2333k.pth"


def build() -> Path:
    cfg = json.loads((REPO / "GPT_SoVITS" / "configs" / "s2.json").read_text(encoding="utf-8"))
    cfg["train"].update({
        "batch_size": 2,
        "epochs": 8,
        "text_low_lr_rate": 0.4,
        "pretrained_s2G": str(S2G),
        "pretrained_s2D": str(S2D),
        "if_save_latest": True,
        "if_save_every_weights": True,
        "save_every_epoch": 2,
        "gpu_numbers": "0",
        "grad_ckpt": False,
        "lora_rank": 32,
    })
    cfg["model"]["version"] = "v4"
    cfg["data"]["exp_dir"] = cfg["s2_ckpt_dir"] = str(LOGS)
    cfg["save_weight_dir"] = "SoVITS_weights_v4"
    cfg["name"] = EXP
    cfg["version"] = "v4"
    path = LOGS / "train_s2.json"
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def main() -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    cfg = build()
    print("配置:", cfg)
    env = dict(os.environ)
    env.update({
        "PYTHONPATH": os.pathsep.join([str(REPO), str(REPO / "GPT_SoVITS")]),
        "PYTHONUTF8": "1",
        "PATH": str(ROOT / "bin") + os.pathsep + env.get("PATH", ""),
        "NO_PROXY": "*",
    })
    cmd = [str(PY), "-u", str(REPO / "GPT_SoVITS" / "s2_train_v3_lora.py"), "-c", str(cfg)]
    print("启动:", " ".join(cmd), flush=True)
    with (LOGS / "train_s2.log").open("a", encoding="utf-8") as log:
        p = subprocess.run(cmd, cwd=str(REPO), env=env, stdout=log, stderr=subprocess.STDOUT)
    print("退出码:", p.returncode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
