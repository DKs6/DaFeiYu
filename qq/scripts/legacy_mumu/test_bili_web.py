"""End-to-end probe of the B站 网页版 CDP driver (launch → navigate → inspect DOM)."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bili_web  # noqa: E402

PROBE = r"""
(() => {
  const txt = el => (el.innerText || el.textContent || '').trim().slice(0, 24);
  const nodes = [...document.querySelectorAll('div,span,button')].filter(e => {
    const t = txt(e);
    return t && (t.includes('点赞') || t.includes('收藏')) && e.offsetParent !== null;
  }).slice(0, 6).map(e => ({tag: e.tagName, cls: (e.className||'').toString().slice(0,40), text: txt(e)}));
  const ta = document.querySelector('textarea');
  const ce = document.querySelector('[contenteditable=true]');
  return JSON.stringify({
    title: document.title,
    url: location.href,
    loggedIn: !!document.querySelector('.header-avatar-wrap, .bili-avatar, [class*=avatar]'),
    likeOrFav: nodes,
    hasTextarea: !!ta,
    hasContentEditable: !!ce,
  });
})()
"""


def main() -> int:
    print("launch:", bili_web.launch(25))
    time.sleep(3)
    print("title:", bili_web.js("document.title"))
    bili_web.js("location.href='https://www.bilibili.com/video/BV1UEnJ6WEs9'")
    time.sleep(8)
    print("probe:", bili_web.js(PROBE))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
