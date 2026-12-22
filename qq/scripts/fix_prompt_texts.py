"""Match each candidate ref to the official 弗洛洛 line list and fix prompt_text."""
from __future__ import annotations

import difflib
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LINES_FILE = ROOT / "cache" / "fururu_lines.json"
CAND = ROOT / "docs" / "voice-ref-candidates2"
OUT = ROOT / "docs" / "voice-audition" / "user_bvids_fixed"
GSVI = "http://127.0.0.1:9880/tts"
TEXT = "这句是用你找的参考合成的，你听听像不像弗洛洛"


def norm(s: str) -> str:
    s = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", s or "")
    return s


def main() -> int:
    from opencc import OpenCC

    cc = OpenCC("t2s")
    raw = json.loads(LINES_FILE.read_text(encoding="utf-8"))
    lines: list[tuple[str, str]] = []
    for ln in raw:
        m = re.match(r"\|vo_\d+_\d+_(title|tx)_s\s*=\s*(.+)", ln)
        if not m:
            continue
        kind, text = m.group(1), m.group(2).strip()
        if kind == "tx":
            lines.append(("", text))
        elif lines:
            lines[-1] = (text, lines[-1][1])
    print(f"官方台词候选 {len(lines)} 条")

    manifest = json.loads((CAND / "manifest.json").read_text(encoding="utf-8"))
    idx = {m["file"]: m for m in manifest}
    pool = [(title, norm(cc.convert(tx))) for title, tx in lines if len(norm(tx)) >= 4]

    picked = []
    for m in manifest:
        if "prompt_text" not in m:
            continue
        heard = norm(cc.convert(m["prompt_text"]))
        best, score = None, 0.0
        for title, cand in pool:
            r = difflib.SequenceMatcher(None, heard, cand).ratio()
            # 也允许“片段匹配”（听到的是台词的一部分）
            if heard and heard in cand:
                r = max(r, 0.9)
            if r > score:
                best, score = (title, cand), r
        m["match_score"] = round(score, 3)
        if best and score >= 0.34:
            m["prompt_text_fixed"] = best[1]
            m["line_title"] = best[0]
            m["prompt_text_fixed_raw"] = next(
                (tx for title, tx in lines if norm(tx) == best[1]), best[1])
            print(f"  {m['file']}: {score:.2f}  ← {best[0] or '?'} | {m['prompt_text_fixed_raw'][:40]}")
        else:
            print(f"  {m['file']}: 未匹配（{score:.2f}），保留原转写")
        picked.append(m)

    (CAND / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                        encoding="utf-8")

    import requests

    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, m in enumerate([x for x in picked if "prompt_text_fixed_raw" in x], 1):
        ref = CAND / m["file"]
        payload = {
            "text": TEXT, "text_lang": "zh", "ref_audio_path": str(ref),
            "prompt_text": m["prompt_text_fixed_raw"], "prompt_lang": "zh",
            "text_split_method": "cut5", "batch_size": 1, "media_type": "wav",
            "streaming_mode": False, "speed_factor": 1.0, "temperature": 0.9,
            "top_k": 10, "top_p": 0.9,
        }
        try:
            r = requests.post(GSVI, json=payload, timeout=240)
        except Exception as exc:  # noqa: BLE001
            print("  合成失败:", exc)
            continue
        if r.status_code != 200:
            print("  HTTP", r.status_code, r.text[:120])
            continue
        out = OUT / f"synth_fixed_{i:02d}.wav"
        out.write_bytes(r.content)
        rows.append({"ref": m["file"], "synth": out.name,
                     "line": m["prompt_text_fixed_raw"], "score": m["match_score"]})
    (OUT / "manifest.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    print(f"\n修正后试听包 {len(rows)} 组 → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
