"""下载 Fun-CosyVoice3-0.5B-2512 的推理文件（跳过 RL 权重和用不到的 onnx）。"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "qq" / "cosyvoice" / "models" / "CosyVoice3-0.5B"
BASE = "https://hf-mirror.com/FunAudioLLM/Fun-CosyVoice3-0.5B-2512/resolve/main/"

FILES = [
    "CosyVoice-BlankEN/config.json",
    "CosyVoice-BlankEN/generation_config.json",
    "CosyVoice-BlankEN/merges.txt",
    "CosyVoice-BlankEN/model.safetensors",
    "CosyVoice-BlankEN/tokenizer_config.json",
    "CosyVoice-BlankEN/vocab.json",
    "campplus.onnx",
    "config.json",
    "configuration.json",
    "cosyvoice3.yaml",
    "flow.pt",
    "hift.pt",
    "llm.pt",
    "speech_tokenizer_v3.onnx",
]


def fetch(remote: str) -> bool:
    dst = OUT / remote
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size > 1000:
        print(f"  已存在 {remote} ({dst.stat().st_size / 2**20:.0f}MB)")
        return True
    tmp = dst.with_suffix(dst.suffix + ".part")
    try:
        req = urllib.request.Request(BASE + remote, headers={"User-Agent": "Mozilla/5.0"})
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
        tmp.replace(dst)
        print(f"  完成 {remote} ({dst.stat().st_size / 2**20:.0f}MB)")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"  失败 {remote}: {str(exc)[:80]}")
        if tmp.exists():
            tmp.unlink()
        return False


def main() -> int:
    ok = True
    for name in FILES:
        ok = fetch(name) and ok
    total = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"模型总大小 {total / 2**30:.2f} GB")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
