"""从 ModelScope 下载 CosyVoice3 推理文件（hf-mirror 限流时用这个）。"""
from __future__ import annotations

import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "qq" / "cosyvoice" / "models" / "CosyVoice3-0.5B"
MODEL_ID = "FunAudioLLM/Fun-CosyVoice3-0.5B-2512"
BASE = "https://www.modelscope.cn/api/v1/models/"
FILES = [
    "config.json",
    "configuration.json",
    "cosyvoice3.yaml",
    "campplus.onnx",
    "speech_tokenizer_v3.onnx",
    "flow.pt",
    "hift.pt",
    "llm.pt",
    "CosyVoice-BlankEN/config.json",
    "CosyVoice-BlankEN/generation_config.json",
    "CosyVoice-BlankEN/merges.txt",
    "CosyVoice-BlankEN/model.safetensors",
    "CosyVoice-BlankEN/tokenizer_config.json",
    "CosyVoice-BlankEN/vocab.json",
]


def fetch(remote: str, retries: int = 4) -> bool:
    dst = OUT / remote
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size > 1000:
        print(f"  已存在 {remote} ({dst.stat().st_size / 2**20:.1f}MB)")
        return True
    url = (BASE + MODEL_ID + "/repo?Revision=master&FilePath="
           + urllib.parse.quote(remote))
    for attempt in range(1, retries + 1):
        tmp = dst.with_suffix(dst.suffix + ".part")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=300) as resp, tmp.open("wb") as f:
                total = 0
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
                    total += len(chunk)
                    if total % (200 << 20) == 0:
                        print(f"    {remote} {total / 2**20:.0f}MB", flush=True)
            if tmp.stat().st_size < 100:
                raise RuntimeError("文件太小，可能不是真内容")
            tmp.replace(dst)
            print(f"  完成 {remote} ({dst.stat().st_size / 2**20:.1f}MB)")
            return True
        except Exception as exc:  # noqa: BLE001
            print(f"  第 {attempt} 次失败 {remote}: {str(exc)[:70]}")
            if tmp.exists():
                tmp.unlink()
            time.sleep(3 * attempt)
    return False


def main() -> int:
    ok = True
    for name in FILES:
        ok = fetch(name) and ok
    files = [p for p in OUT.rglob("*") if p.is_file()]
    print(f"已下 {len(files)} 个文件，共 {sum(p.stat().st_size for p in files) / 2**30:.2f} GB")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
