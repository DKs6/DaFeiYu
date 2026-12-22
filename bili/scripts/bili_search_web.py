"""Search B站 through the browser (avoids the 412 WBI wall)."""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_web  # noqa: E402

COLLECT = r"""
(() => {
  const seen = new Set();
  const out = [];
  const cards = document.querySelectorAll('.bili-video-card, .video-list-item, .bili-video-card__wrap');
  const push = (bv, title) => {
    if (!bv || seen.has(bv)) return;
    seen.add(bv);
    out.push({bvid: bv, title: (title || '').trim().replace(/\s+/g, ' ').slice(0, 80)});
  };
  for (const card of cards) {
    const a = card.querySelector('a[href*="/video/BV"]');
    if (!a) continue;
    const m = (a.getAttribute('href') || '').match(/video\/(BV[0-9A-Za-z]+)/);
    if (!m) continue;
    const tEl = card.querySelector('.bili-video-card__info--tit, .title, h3');
    const title = (tEl && tEl.innerText) || a.getAttribute('title') || '';
    push(m[1], title);
    if (out.length >= %d) break;
  }
  if (out.length < 3) {
    for (const a of document.querySelectorAll('a[href*="/video/BV"]')) {
      const m = (a.getAttribute('href') || '').match(/video\/(BV[0-9A-Za-z]+)/);
      if (m) push(m[1], a.getAttribute('title') || a.innerText);
      if (out.length >= %d) break;
    }
  }
  return JSON.stringify({url: location.href, items: out});
})()
"""


def search(keyword: str, limit: int = 12) -> list[dict]:
    url = "https://search.bilibili.com/video?keyword=" + urllib.parse.quote(keyword)
    bili_web.js(f"location.href={json.dumps(url)}; 'ok'")
    items: list[dict] = []
    for _ in range(4):
        time.sleep(3)
        raw = bili_web.js(COLLECT % (limit, limit))
        try:
            data = json.loads(json.loads(raw))
        except Exception:  # noqa: BLE001
            continue
        items = data.get("items") or []
        if len(items) >= 3:
            break
    return items


def main(argv: list[str]) -> int:
    kw = argv[0] if argv else "AI相关技术"
    print("cdp:", bili_web.cdp_alive())
    items = search(kw)
    print(f"{len(items)} 条")
    for it in items[:8]:
        print(" ", it["bvid"], it["title"][:50])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
