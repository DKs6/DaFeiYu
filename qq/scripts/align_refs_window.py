"""Fast alignment: transcribe a 20s window around each ref, match to official lines."""
from __future__ import annotations

import difflib
import json
import os
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
os.environ.setdefault("NO_PROXY", "*")

CACHE = ROOT / "cache" / "fururu"
CAND = ROOT / "docs" / "voice-ref-candidates2"
LINES = ROOT / "cache" / "fururu_lines.json"
PAD = 4.0


def norm(s: str) -> str:
    return re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", s or "")


def main() -> int:
    import soundfile as sf
    from opencc import OpenCC
    from transformers import pipeline

    cc = OpenCC("t2s")
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device=-1)

    raw = json.loads(LINES.read_text(encoding="utf-8"))
    official: list[tuple[str, str]] = []
    for ln in raw:
        m = re.match(r"\|vo_\d+_\d+_(title|tx)_s\s*=\s*(.+)", ln)
        if not m:
            continue
        if m.group(1) == "tx":
            official.append(("", m.group(2).strip()))
        elif official:
            official[-1] = (m.group(2).strip(), official[-1][1])
    pool = [(t, norm(tx)) for t, tx in official if len(norm(tx)) >= 4]
    print(f"官方台词 {len(pool)} 条")

    manifest = json.loads((CAND / "manifest.json").read_text(encoding="utf-8"))
    audio_cache: dict[str, tuple] = {}
    hits = 0
    for m in manifest:
        bvid = m["bvid"]
        if bvid not in audio_cache:
            x, sr = sf.read(str(CACHE / f"{bvid}.wav"))
            if getattr(x, "ndim", 1) > 1:
                x = x.mean(axis=1)
            audio_cache[bvid] = (x, sr)
        x, sr = audio_cache[bvid]
        s = max(0, int((m["start"] - PAD) * sr))
        e = min(len(x), int((m["start"] + m["secs"] + PAD) * sr))
        seg = x[s:e]
        try:
            tr = asr({"raw": seg, "sampling_rate": sr}, generate_kwargs={"language": "zh"})
            heard = norm(cc.convert((tr.get("text") or "").strip()))
        except Exception as exc:  # noqa: BLE001
            print(f"{m['file']}: 转写失败 {exc}")
            continue
        best, score = None, 0.0
        for title, cand in pool:
            r = difflib.SequenceMatcher(None, heard, cand).ratio()
            if heard and heard in cand:
                r = max(r, 0.92)
            if r > score:
                best, score = (title, cand), r
        m["heard"] = heard
        m["match_score"] = round(score, 2)
        if best and score >= 0.5:
            m["prompt_text"] = next(tx for t, tx in official if norm(tx) == best[1])
            m["line_title"] = best[0]
            hits += 1
            print(f"✓ {m['file']} {score:.2f} ← {m['prompt_text'][:40]}")
        else:
            m["prompt_text"] = heard or m.get("prompt_text", "")
            print(f"· {m['file']} {score:.2f} 用转写 {m['prompt_text'][:40]}")
    (CAND / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    print(f"\n命中官方台词 {hits}/{len(manifest)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
