"""Run GPT-SoVITS dataset prep for the 弗洛洛 fine-tune (steps 1-3)."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT / "gsvi" / "GPT-SoVITS-main"
PY = ROOT / "gsvi" / ".venv" / "Scripts" / "python.exe"
DATASET = ROOT / "cache" / "ft_dataset"
LIST = DATASET / "list.txt"
EXP = "fururu"
OPT = REPO / "logs" / EXP
BERT = REPO / "GPT_SoVITS" / "pretrained_models" / "chinese-roberta-wwm-ext-large"
HUBERT = REPO / "GPT_SoVITS" / "pretrained_models" / "chinese-hubert-base"
S2G = REPO / "GPT_SoVITS" / "pretrained_models" / "gsv-v4-pretrained" / "s2Gv4.pth"


def env() -> dict:
    e = dict(os.environ)
    e.update({
        "inp_text": str(LIST),
        "inp_wav_dir": str(DATASET),
        "exp_name": EXP,
        "i_part": "0",
        "all_parts": "1",
        "opt_dir": str(OPT),
        "bert_pretrained_dir": str(BERT),
        "cnhubert_base_dir": str(HUBERT),
        "pretrained_s2G": str(S2G),
        "version": "v4",
        "is_half": "True",
        "NO_PROXY": "*",
        "PYTHONPATH": os.pathsep.join([str(REPO), str(REPO / "GPT_SoVITS")]),
        "PYTHONUTF8": "1",
        "PATH": str(ROOT / "bin") + os.pathsep + os.environ.get("PATH", ""),
        "s2config_path": str(REPO / "GPT_SoVITS" / "configs" / "s2v2ProPlus.json"),
    })
    return e


def run(script: str, tag: str) -> bool:
    t0 = time.time()
    print(f"\n=== {tag} ===", flush=True)
    r = subprocess.run([str(PY), "-u", str(REPO / "GPT_SoVITS" / "prepare_datasets" / script)],
                       cwd=str(REPO), env=env(), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=7200)
    tail = (r.stdout or "").strip().splitlines()[-6:]
    for line in tail:
        print("  " + line, flush=True)
    if r.returncode != 0:
        err = (r.stderr or "").strip().splitlines()[-8:]
        print("  失败，stderr：", flush=True)
        for line in err:
            print("   " + line, flush=True)
        return False
    print(f"  用时 {time.time()-t0:.0f}s", flush=True)
    return True


def main() -> int:
    OPT.mkdir(parents=True, exist_ok=True)
    if not LIST.exists():
        print("缺 list.txt")
        return 1
    for script, tag in (("1-get-text.py", "文本特征"),
                        ("2-get-hubert-wav32k.py", "HuBERT 特征"),
                        ("3-get-semantic.py", "语义 token")):
        if not run(script, tag):
            return 1
    print("\n全部特征提取完成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
