"""Re-synthesize the audition pack using the (now corrected) prompt texts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CAND = ROOT / "docs" / "voice-ref-candidates2"
OUT = ROOT / "docs" / "voice-audition" / "user_bvids_aligned"
GSVI = "http://127.0.0.1:9880/tts"
TEXT = "这句是用你找的参考合成的，你听听像不像弗洛洛"


def main() -> int:
    manifest = json.loads((CAND / "manifest.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, m in enumerate(manifest, 1):
        text = (m.get("prompt_text") or "").strip()
        if not text:
            print(f"#{i} 没有 prompt_text，跳过")
            continue
        payload = {
            "text": TEXT, "text_lang": "zh", "ref_audio_path": str(CAND / m["file"]),
            "prompt_text": text, "prompt_lang": "zh", "text_split_method": "cut5",
            "batch_size": 1, "media_type": "wav", "streaming_mode": False,
            "speed_factor": 1.0, "temperature": 0.9, "top_k": 10, "top_p": 0.9,
        }
        try:
            r = requests.post(GSVI, json=payload, timeout=240)
        except Exception as exc:  # noqa: BLE001
            print(f"#{i} 合成失败: {exc}")
            continue
        if r.status_code != 200:
            print(f"#{i} HTTP {r.status_code}: {r.text[:120]}")
            continue
        out = OUT / f"synth_{i:02d}.wav"
        out.write_bytes(r.content)
        rows.append({"ref": m["file"], "synth": out.name, "prompt_text": text,
                     "score": m.get("match_score"), "secs": m.get("secs")})
        print(f"#{i} {m['file']} → {out.name} | {text[:36]}")
    (OUT / "manifest.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    print(f"\n{len(rows)} 组 → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
