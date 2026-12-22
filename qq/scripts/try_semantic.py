"""Try candidate s2 configs until the semantic extractor loads the v4 checkpoint."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT / "gsvi" / "GPT-SoVITS-main"
PY = ROOT / "gsvi" / ".venv" / "Scripts" / "python.exe"
DATASET = ROOT / "cache" / "ft_dataset"
OPT = REPO / "logs" / "fururu"
S2G = REPO / "GPT_SoVITS" / "pretrained_models" / "gsv-v4-pretrained" / "s2Gv4.pth"
CANDS = ["s2.json", "s2v2Pro.json", "s2v2ProPlus.json"]


def base_env() -> dict:
    e = dict(os.environ)
    e.update({
        "inp_text": str(DATASET / "list.txt"),
        "inp_wav_dir": str(DATASET),
        "exp_name": "fururu",
        "i_part": "0",
        "all_parts": "1",
        "opt_dir": str(OPT),
        "pretrained_s2G": str(S2G),
        "version": "v4",
        "is_half": "True",
        "NO_PROXY": "*",
        "PYTHONPATH": os.pathsep.join([str(REPO), str(REPO / "GPT_SoVITS")]),
        "PYTHONUTF8": "1",
        "PATH": str(ROOT / "bin") + os.pathsep + os.environ.get("PATH", ""),
    })
    return e


def main() -> int:
    for cand in CANDS:
        e = base_env()
        e["s2config_path"] = str(REPO / "GPT_SoVITS" / "configs" / cand)
        print(f"\n== 试 {cand}", flush=True)
        r = subprocess.run([str(PY), "-u", str(REPO / "GPT_SoVITS" / "prepare_datasets" / "3-get-semantic.py")],
                           cwd=str(REPO), env=e, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=3600)
        if r.returncode == 0:
            print(f"  成功：{cand}", flush=True)
            return 0
        err = (r.stderr or "").strip().splitlines()[-3:]
        for line in err:
            print("  " + line.strip()[:150], flush=True)
    print("\n全部失败")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
