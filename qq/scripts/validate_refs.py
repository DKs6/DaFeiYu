"""Validate reference clips by synthesising a probe sentence with each one.

Some clips make the model collapse (output < 1 s). We keep only references that
produce a sane duration and mark them `ok` in the manifest.

    python scripts/validate_refs.py
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "gsvi" / "ref" / "lib"
MANIFEST = LIB / "manifest.json"
URL = "http://127.0.0.1:9880/tts"
PROBE = "今天天气不错，我去看看视频。"


def synth(ref: Path, text: str, prompt: str) -> int:
    body = json.dumps({
        "text": text, "text_lang": "zh",
        "ref_audio_path": str(ref), "prompt_text": prompt, "prompt_lang": "zh",
        "text_split_method": "cut5", "media_type": "wav", "streaming_mode": False,
    }).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        return len(resp.read())


def wav_seconds(nbytes: int) -> float:
    return max(0.0, (nbytes - 44) / 64000.0)  # 32k mono 16-bit


def main() -> int:
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for item in items:
        ref = LIB / item["file"]
        if not ref.exists():
            item["ok"] = False
            print(f'missing {item["file"]}')
            continue
        try:
            size = synth(ref, PROBE, item["text"])
            secs = wav_seconds(size)
        except Exception as exc:  # noqa: BLE001
            print(f'ERR {item["file"]}: {exc}')
            item["ok"] = False
            continue
        item["ok"] = 1.0 <= secs <= 30.0
        item["probe_seconds"] = round(secs, 2)
        print(f'{"ok " if item["ok"] else "BAD"} {item["file"]:18s} {secs:5.2f}s  {item["text"][:22]}')
        time.sleep(0.2)
    MANIFEST.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    good = [i for i in items if i.get("ok")]
    print(f"\nusable {len(good)}/{len(items)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
