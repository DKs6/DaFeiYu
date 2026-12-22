"""Normalize the game voice pack to 32k mono s16 PCM (ffmpeg), so later steps are simple."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "cache" / "fururu_rar" / "弗洛洛"
DST = ROOT / "cache" / "game_voice_pcm"
FFMPEG = ROOT / "bin" / "ffmpeg.exe"


def main() -> int:
    DST.mkdir(parents=True, exist_ok=True)
    files = sorted(SRC.glob("*.wav"))
    print(f"转换 {len(files)} 个文件…")
    ok = fail = 0
    for i, f in enumerate(files, 1):
        out = DST / f.name
        if out.exists() and out.stat().st_size > 1000:
            ok += 1
            continue
        r = subprocess.run([str(FFMPEG), "-y", "-loglevel", "error", "-i", str(f),
                            "-ac", "1", "-ar", "32000", "-c:a", "pcm_s16le", str(out)],
                           capture_output=True, timeout=120)
        if out.exists() and out.stat().st_size > 1000:
            ok += 1
        else:
            fail += 1
            if fail <= 3:
                print("  失败:", f.name, (r.stderr or b"").decode("utf-8", "replace")[:120])
        if i % 50 == 0:
            print(f"  {i}/{len(files)}")
    print(f"完成：成功 {ok}，失败 {fail} → {DST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
