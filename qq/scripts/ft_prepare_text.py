"""Regenerate text features only (after transcript corrections)."""
from __future__ import annotations

import os
import shutil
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
LOGS = REPO / "logs" / "fururu"
BERT = REPO / "GPT_SoVITS" / "pretrained_models" / "chinese-roberta-wwm-ext-large"


def main() -> int:
    bert_dir = LOGS / "3-bert"
    if bert_dir.exists():
        shutil.rmtree(bert_dir, ignore_errors=True)
    for f in ("2-name2text-0.txt", "2-name2text.txt"):
        (LOGS / f).unlink(missing_ok=True)

    env = dict(os.environ)
    env.update({
        "inp_text": str(DATASET / "list.txt"),
        "inp_wav_dir": str(DATASET),
        "exp_name": "fururu",
        "i_part": "0",
        "all_parts": "1",
        "opt_dir": str(LOGS),
        "bert_pretrained_dir": str(BERT),
        "version": "v4",
        "is_half": "True",
        "NO_PROXY": "*",
        "PYTHONPATH": os.pathsep.join([str(REPO), str(REPO / "GPT_SoVITS")]),
        "PYTHONUTF8": "1",
        "PATH": str(ROOT / "bin") + os.pathsep + env.get("PATH", ""),
    })
    t0 = time.time()
    r = subprocess.run([str(PY), "-u", str(REPO / "GPT_SoVITS" / "prepare_datasets" / "1-get-text.py")],
                       cwd=str(REPO), env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=7200)
    print("退出码", r.returncode, f"用时 {time.time()-t0:.0f}s")
    if r.returncode != 0:
        for line in (r.stderr or "").strip().splitlines()[-6:]:
            print("  " + line)
        return 1
    part = LOGS / "2-name2text-0.txt"
    if not part.exists():
        print("没有生成 2-name2text-0.txt")
        return 1
    shutil.copy2(part, LOGS / "2-name2text.txt")
    n = len((LOGS / "2-name2text.txt").read_text(encoding="utf-8").strip().splitlines())
    print(f"文本特征 {n} 行 → 已合并为 2-name2text.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
