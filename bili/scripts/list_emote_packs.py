"""List the emote packages available to her account (small + big stickers)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402


def main() -> int:
    data = bili_api._open("https://api.bilibili.com/x/emote/user/panel/web?business=reply")
    print("code:", data.get("code"), "| msg:", data.get("message"))
    packages = (data.get("data") or {}).get("packages") or []
    print(f"共 {len(packages)} 个表情包")
    for p in packages[:20]:
        emotes = p.get("emotes") or []
        print(f"\n[{p.get('text') or p.get('name')}] id={p.get('id')} 共 {len(emotes)} 个")
        for e in emotes[:6]:
            print(f"   {e.get('text'):16s} {str(e.get('url'))[:60]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
