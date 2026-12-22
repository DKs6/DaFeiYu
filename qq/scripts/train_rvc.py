"""RVC 训练流水线：预处理 → 提取 f0 → 提取 hubert → 训练 → 建索引。

用法（在 DaFeiYu 下）：
  python qq/scripts/train_rvc.py pre      只跑前三步（预处理/特征）
  python qq/scripts/train_rvc.py train    只跑训练
  python qq/scripts/train_rvc.py index    只建索引
  python qq/scripts/train_rvc.py all      全跑
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]              # DaFeiYu
RVC = ROOT / "qq" / "rvc"
REPO = RVC / "repo"
PY = RVC / ".venv310" / "Scripts" / "python.exe"
DATASET = RVC / "dataset" / "fururu32"
EXP = "fururu32"
EXP_DIR = REPO / "logs" / EXP
LOG = RVC / "train.log"

EPOCHS = 100
SAVE_EVERY = 25
BATCH = 4


def run(cmd: list[str], note: str) -> None:
    print(f"\n===== {note} =====", flush=True)
    print(" ".join(cmd), flush=True)
    t0 = time.time()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO) + os.pathsep + env.get("PYTHONPATH", "")
    # RVC 的 load_audio 依赖 PATH 里的 ffmpeg
    env["PATH"] = str(ROOT / "qq" / "bin") + os.pathsep + env.get("PATH", "")
    tail: list[str] = []
    with LOG.open("a", encoding="utf-8") as log:
        log.write(f"\n===== {note} {time.strftime('%H:%M:%S')} =====\n{cmd}\n")
        log.flush()
        proc = subprocess.Popen(cmd, cwd=str(REPO), stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, env=env,
                                encoding="utf-8", errors="replace", bufsize=1)
        assert proc.stdout is not None
        for line in proc.stdout:
            log.write(line)
            log.flush()
            if line.strip():
                tail.append(line.rstrip())
                if len(tail) > 40:
                    tail.pop(0)
        code = proc.wait()
    print("\n".join(tail[-12:]), flush=True)
    print(f"{note} 结束，耗时 {time.time() - t0:.0f}s，返回码 {code}", flush=True)
    if code != 0:
        raise SystemExit(f"{note} 失败，日志见 {LOG}")


def pre() -> None:
    run([str(PY), "-m", "train.preprocess", str(DATASET), "32000", "4",
         str(EXP_DIR), "0", "3.0"], "预处理")
    run([str(PY), "-m", "train.dataset.extract_f0", "cuda", "1", "0", "0",
         str(EXP_DIR), "True"], "提取 f0（rmvpe）")
    run([str(PY), "-m", "train.dataset.extract_hubert_feature", "cuda", "1", "0", "0",
         str(EXP_DIR), "v2", "True"], "提取 hubert")


def train() -> None:
    run([str(PY), "-m", "train.train", "-e", EXP, "-sr", "32k", "-f0", "1",
         "-bs", str(BATCH), "-g", "0", "-te", str(EPOCHS), "-se", str(SAVE_EVERY),
         "-pg", "assets/pretrained_v2/f0G32k.pth",
         "-pd", "assets/pretrained_v2/f0D32k.pth",
         "-l", "0", "-c", "0", "-sw", "1", "-v", "v2"], "训练")


def index() -> None:
    run([str(PY), "-m", "train.train_index", str(EXP_DIR), "v2", str(EXP_DIR),
         "4", "single"], "建索引")


def main(argv: list[str]) -> int:
    step = (argv[0] if argv else "all").lower()
    LOG.parent.mkdir(parents=True, exist_ok=True)
    EXP_DIR.mkdir(parents=True, exist_ok=True)
    if step in ("all", "pre"):
        pre()
    if step in ("all", "train"):
        train()
    if step in ("all", "index"):
        index()
    print("\n完成。权重在 logs/%s/" % EXP)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
