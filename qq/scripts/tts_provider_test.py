"""Call AstrBot's EdgeTTS provider in-process, exactly like the pipeline would.

    python scripts/tts_provider_test.py "测试一下语音"
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "astrbot" / ".venv" / "Lib" / "site-packages"))


async def main(text: str) -> int:
    from astrbot.core.provider.sources.edge_tts_source import ProviderEdgeTTS

    cfg = json.loads((ROOT / "astrbot" / "data" / "cmd_config.json").read_text(encoding="utf-8-sig"))
    provider_cfg = next(p for p in cfg["provider"] if p["id"] == "edge_tts")
    prov = ProviderEdgeTTS(provider_cfg, cfg.get("provider_settings", {}))
    path = await prov.get_audio(text)
    print("audio:", path)
    if path and Path(path).exists():
        print("size:", Path(path).stat().st_size, "bytes")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "测试一下语音")))
