"""Import manually recorded 弗洛洛 lines: convert → ASR → screen → install as refs.

用法：
  1) 把录好的文件丢进 qq/cache/fururu_manual/（wav/mp3/m4a 都行）
  2) python scripts/import_manual_refs.py
  3) 听 qq/docs/voice-audition/manual/ 里的合成样本

规则：参考必须 3~10 秒、单人、无 BGM（安静处要低于 -45dB）。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "cache" / "fururu_manual"
LIB = ROOT / "gsvi" / "ref" / "lib"
MANIFEST = LIB / "manifest.json"
FFMPEG = ROOT / "bin" / "ffmpeg.exe"
SR = 32000

os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("NO_PROXY", "*")


def to_mono(src: Path) -> tuple[Path, np.ndarray]:
    dst = INBOX / f"{src.stem}.mono.wav"
    subprocess.run([str(FFMPEG), "-y", "-i", str(src), "-ac", "1", "-ar", str(SR), str(dst)],
                   capture_output=True, timeout=300)
    with wave.open(str(dst), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return dst, x


def silence_stats(x: np.ndarray) -> tuple[float, float]:
    frame = int(SR * 0.03)
    n = len(x) // frame
    frames = x[: n * frame].reshape(n, frame)
    rdb = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-9)
    return float(np.percentile(rdb, 10)), float((rdb < -45).mean() * 100)


def main() -> int:
    files = [p for p in INBOX.glob("*") if p.suffix.lower() in (".wav", ".mp3", ".m4a", ".flac", ".ogg")
             and not p.stem.endswith(".mono")]
    if not files:
        print(f"往 {INBOX} 里放录音再跑。")
        return 1
    from transformers import pipeline

    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device=-1)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else []
    kept = []
    for src in sorted(files):
        mono, x = to_mono(src)
        secs = len(x) / SR
        floor, silent = silence_stats(x)
        print(f"\n{src.name}: {secs:.2f}s 底噪{floor:.1f}dB 静音{silent:.1f}%")
        if not 3.0 <= secs <= 10.0:
            print("  跳过：长度不在 3~10 秒")
            continue
        if silent < 5:
            print("  跳过：几乎没有静音（可能有 BGM）")
            continue
        try:
            tr = asr({"raw": x, "sampling_rate": SR}, generate_kwargs={"language": "zh"})
            text = (tr.get("text") or "").strip()
        except Exception as exc:  # noqa: BLE001
            print("  转写失败:", exc)
            continue
        print(f"  文本：{text[:40]}")
        target = LIB / f"manual_{src.stem}.wav"
        shutil.copy2(mono, target)
        manifest.append({
            "file": target.name, "text": text, "emotion": "calm",
            "mood": "calm", "secs": round(secs, 2), "source": "manual",
        })
        kept.append(target.name)
        mono.unlink(missing_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n装入 {len(kept)} 条 → {LIB}")
    print("重启 AstrBot 后发 /试听 听效果")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
