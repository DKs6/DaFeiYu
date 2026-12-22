"""Apply the corrected CSV → build training list.txt and dataset folder for GPT-SoVITS."""
from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "docs" / "game-voice-corrected.csv"
PCM = ROOT / "cache" / "game_voice_pcm"
ASR = ROOT / "cache" / "game_voice_sv.jsonl"
OUT_DIR = ROOT / "cache" / "ft_dataset"
OUT_LIST = OUT_DIR / "list.txt"
SPK = "fururu"


def main() -> int:
    if not CSV.exists():
        print(f"没找到 {CSV}（先把导出的 CSV 放这里）")
        return 1
    asr = {}
    for line in ASR.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        asr[r["file"]] = r
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    kept, total = [], 0.0
    with CSV.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            f = (row.get("file") or "").strip()
            correct = (row.get("correct") or "").strip()
            if not f or correct.lower() == "bad":
                continue
            text = correct if correct.lower() != "ok" else (row.get("asr") or "").strip()
            if not text:
                continue
            src = PCM / f
            if not src.exists():
                continue
            dst = OUT_DIR / f
            if not dst.exists():
                shutil.copy2(src, dst)
            kept.append((dst, text))
            total += float(row.get("secs") or 0)
    with OUT_LIST.open("w", encoding="utf-8") as fh:
        for path, text in kept:
            fh.write(f"{path}|{SPK}|zh|{text}\n")
    print(f"保留 {len(kept)} 条 | 合计 {total/60:.1f} 分钟")
    print(f"list.txt → {OUT_LIST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
