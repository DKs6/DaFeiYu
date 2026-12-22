"""Find non-弗洛洛 clips in the game pack: pitch outliers, long multi-speaker scenes."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
INV = ROOT / "cache" / "game_voice_inventory.json"
OUT = ROOT / "cache" / "game_voice_clean.json"
BAD_STEM = "zh_vo_Main_Linaxita_2_7_47_5"


def main() -> int:
    rows = json.loads(INV.read_text(encoding="utf-8"))
    print(f"总 {len(rows)} 条")
    low = [r for r in rows if 0 < r["f0"] < 185]
    high = [r for r in rows if r["f0"] > 300]
    long_ = [r for r in rows if r["secs"] > 12]
    quiet = [r for r in rows if r["rms"] < 0.01]
    suspicious = {r["file"] for r in low + high + long_ + quiet}
    suspicious |= {r["file"] for r in rows if BAD_STEM in r["file"]}

    print(f"F0 < 185Hz（偏低，像老人/男声）: {len(low)}")
    for r in low[:6]:
        print(f"  {r['file']} f0={r['f0']} {r['secs']}s")
    print(f"F0 > 300Hz（偏高，像小孩）: {len(high)}")
    for r in high[:6]:
        print(f"  {r['file']} f0={r['f0']} {r['secs']}s")
    print(f"时长 > 12s（可能是多人场景）: {len(long_)}")
    for r in long_[:6]:
        print(f"  {r['file']} {r['secs']}s f0={r['f0']}")
    print(f"整体偏小（RMS<0.01）: {len(quiet)}")
    print(f"\n疑似非弗洛洛合计: {len(suspicious)}")

    clean = [r for r in rows if r["file"] not in suspicious]
    total = sum(r["secs"] for r in clean)
    print(f"干净可用: {len(clean)} 条，{total/60:.1f} 分钟")
    OUT.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已存 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
