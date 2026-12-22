"""C: install the confirmed ref, then A/B compare old vs new reference."""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "gsvi" / "ref" / "lib"
MANIFEST = LIB / "manifest.json"
CAND = ROOT / "docs" / "voice-ref-candidates2"
OUT = ROOT / "docs" / "voice-audition" / "ab_ref02"
GSVI = "http://127.0.0.1:9880/tts"
TEXT = "今天晚上有点冷，你要不要早点睡"


def synth(ref: Path, prompt: str, out: Path) -> bool:
    payload = {
        "text": TEXT, "text_lang": "zh", "ref_audio_path": str(ref),
        "prompt_text": prompt, "prompt_lang": "zh", "text_split_method": "cut5",
        "batch_size": 1, "media_type": "wav", "streaming_mode": False,
        "speed_factor": 1.0, "temperature": 0.9, "top_k": 10, "top_p": 0.9,
    }
    try:
        r = requests.post(GSVI, json=payload, timeout=240)
    except Exception as exc:  # noqa: BLE001
        print("  合成异常:", exc)
        return False
    if r.status_code != 200:
        print("  HTTP", r.status_code, r.text[:120])
        return False
    out.write_bytes(r.content)
    return True


def main() -> int:
    src = CAND / "ref_02_BV1Js8Tz5EyX_386s.wav"
    if not src.exists():
        print("找不到候选:", src)
        return 1
    dst = LIB / "manual_ref02.wav"
    shutil.copy2(src, dst)
    line = "来吧，让我们一起，完成这场万众期待的演奏。"

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest = [m for m in manifest if m.get("file") != dst.name]
    manifest.append({"file": dst.name, "text": line, "expected": line,
                     "emotion": "calm", "start": 386.0, "duration": 3.45,
                     "source": "BV1Js8Tz5EyX", "added": time.strftime("%Y-%m-%d %H:%M")})
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已装入参考库：{dst.name}（共 {len(manifest)} 条）")

    OUT.mkdir(parents=True, exist_ok=True)
    # 老参考：warm 桶里的一条
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "v", ROOT / "astrbot" / "data" / "plugins" / "dafeiyu_voice" / "main.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    old_ref, old_prompt, _, _ = mod.pick_ref("warm")
    print("老参考:", old_ref.name)

    ok_old = synth(old_ref, old_prompt, OUT / "A_老参考.wav")
    ok_new = synth(dst, line, OUT / "B_新参考_ref02.wav")
    print("A 老参考:", ok_old, "| B 新参考:", ok_new)
    print("输出目录:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
