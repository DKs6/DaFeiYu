"""Get 弗洛洛 voice files from Fandom via the MediaWiki API (page HTML is 403)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "fururu_wiki"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126"}

API = "https://wutheringwaves.fandom.com/api.php"
PAGE = "Phrolova/Voicelines/Chinese"


def api(params: dict) -> dict:
    p = {"format": "json", **params}
    r = requests.get(API, params=p, headers=UA, timeout=30)
    r.raise_for_status()
    return r.json()


def main() -> int:
    # 1) 拿页面 wikitext，找 File:xxx
    d = api({"action": "parse", "page": PAGE, "prop": "wikitext"})
    if "error" in d:
        print("API 错误:", d["error"])
        return 1
    text = (d.get("parse") or {}).get("wikitext", {}).get("*", "")
    files = sorted(set(re.findall(r"(?:File|Image):([^|\]\n]+\.(?:ogg|mp3|wav|m4a))", text, re.I)))
    print(f"页面里引用音频文件 {len(files)} 个")
    for f in files[:6]:
        print("  ", f)

    # 2) 批量解析成直链
    urls: list[tuple[str, str]] = []
    for i in range(0, len(files), 20):
        batch = files[i:i + 20]
        d = api({"action": "query", "titles": "|".join(f"File:{f}" for f in batch),
                 "prop": "imageinfo", "iiprop": "url"})
        for page in ((d.get("query") or {}).get("pages") or {}).values():
            info = (page.get("imageinfo") or [{}])[0]
            if info.get("url"):
                urls.append((page.get("title", ""), info["url"]))
    print(f"解析出直链 {len(urls)} 条")
    for title, u in urls[:6]:
        print("  ", title[:40], "→", u[:100])

    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / "urls.json").write_text(json.dumps(urls, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
