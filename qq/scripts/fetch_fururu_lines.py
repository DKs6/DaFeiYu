"""Pull 弗洛洛 Chinese voice-line text from public pages (for prompt_text correction)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "cache" / "fururu_lines.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126"}

PAGES = [
    "https://genshin-builds.com/cn/wuthering-waves/characters/phrolova/info",
    "https://genshin-builds.com/zh-tw/wuthering-waves/characters/phrolova/info",
]


def extract(html: str) -> list[str]:
    text = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.I)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "\n", text)
    text = text.replace("&quot;", '"').replace("&#39;", "'").replace("&amp;", "&")
    lines = [ln.strip() for ln in text.splitlines()]
    out = []
    for ln in lines:
        if 6 <= len(ln) <= 60 and re.search(r"[\u4e00-\u9fa5]", ln):
            if ln not in out:
                out.append(ln)
    return out


def main() -> int:
    all_lines: list[str] = []
    for url in PAGES:
        try:
            r = requests.get(url, timeout=30, headers=UA)
            print(f"{url} → {r.status_code}, {len(r.text)} bytes")
        except Exception as exc:  # noqa: BLE001
            print("失败:", exc)
            continue
        lines = extract(r.text)
        print(f"  抽到中文行 {len(lines)}")
        all_lines += [ln for ln in lines if ln not in all_lines]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(all_lines, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n合计 {len(all_lines)} 行 → {OUT}")
    for ln in all_lines[:12]:
        print("  ", ln[:50])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
