"""Transcribe the whole videos with timestamps, then align each ref clip to its line."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / ".cache" / "hf"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("NO_PROXY", "*")

CACHE = ROOT / "cache" / "fururu"
CAND = ROOT / "docs" / "voice-ref-candidates2"
LINES = ROOT / "cache" / "fururu_lines.json"
OUTJSON = ROOT / "cache" / "ref_lines.json"


def norm(s: str) -> str:
    return re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", s or "")


def main() -> int:
    import soundfile as sf
    from opencc import OpenCC
    from transformers import pipeline

    cc = OpenCC("t2s")
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device=-1,
                   chunk_length_s=30)
    segs_by_bvid: dict[str, list[dict]] = {}
    for bvid in ("BV1Js8Tz5EyX", "BV1wn8XzyEA4"):
        wav = CACHE / f"{bvid}.wav"
        if not wav.exists():
            print("缺音频:", wav)
            continue
        audio, sr = sf.read(str(wav))
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        print(f"{bvid}: {len(audio)/sr:.0f}s 转写中…")
        tr = asr({"raw": audio, "sampling_rate": sr},
                 return_timestamps=True, generate_kwargs={"language": "zh"})
        segs = []
        for ch in tr.get("chunks") or []:
            ts = ch.get("timestamp") or (0, 0)
            segs.append({"from": float(ts[0] or 0), "to": float(ts[1] or 0),
                         "text": (ch.get("text") or "").strip()})
        segs_by_bvid[bvid] = segs
        print(f"  段数 {len(segs)}")

    # 官方台词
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

    manifest = json.loads((CAND / "manifest.json").read_text(encoding="utf-8"))
    result = []
    import difflib

    for m in manifest:
        segs = segs_by_bvid.get(m["bvid"]) or []
        start, end = m["start"], m["start"] + m["secs"]
        heard = "".join(s["text"] for s in segs if s["to"] > start - 0.4 and s["from"] < end + 0.4)
        heard = norm(cc.convert(heard))
        best, score = None, 0.0
        for title, cand in pool:
            r = difflib.SequenceMatcher(None, heard, cand).ratio()
            if heard and heard in cand:
                r = max(r, 0.92)
            if r > score:
                best, score = (title, cand), r
        m["heard"] = heard
        m["match_score"] = round(score, 2)
        if best and score >= 0.45:
            m["prompt_text"] = next(tx for t, tx in official if norm(tx) == best[1])
            m["line_title"] = best[0]
            flag = "✓"
        else:
            m["prompt_text"] = heard or m.get("prompt_text", "")
            flag = "·"
        print(f"{flag} {m['file']}: {score:.2f} {m['prompt_text'][:44]}")
        result.append(m)

    (CAND / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    OUTJSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n匹配 ≥0.45：{sum(1 for r in result if r['match_score'] >= 0.45)}/{len(result)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
