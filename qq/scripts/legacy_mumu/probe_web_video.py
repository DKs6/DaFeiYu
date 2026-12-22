"""Probe the logged-in B站 web page: login state, like/fav/comment elements."""
from __future__ import annotations

import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bili_web  # noqa: E402

LOGIN_PROBE = r"""
(() => {
  const has = sel => !!document.querySelector(sel);
  return JSON.stringify({
    url: location.href,
    avatar: has('.header-avatar-wrap') || has('.bili-avatar'),
    loginBtn: has('.header-login-entry') || has('.login-btn'),
    name: (document.querySelector('.header-entry-mini, .nickname, .bili-avatar')?.textContent || '').trim().slice(0,12),
  });
})()
"""

VIDEO_PROBE = r"""
(() => {
  const txt = el => (el.innerText || el.textContent || '').trim().replace(/\s+/g,' ').slice(0, 20);
  const visible = el => el.offsetParent !== null;
  const items = [...document.querySelectorAll('div,span,button')]
    .filter(e => visible(e) && /点赞|收藏|投币/.test(txt(e)))
    .slice(0, 8)
    .map(e => ({cls: (e.className||'').toString().slice(0,36), text: txt(e)}));
  const ta = [...document.querySelectorAll('textarea')].filter(visible).length;
  const ce = [...document.querySelectorAll('[contenteditable=true]')].filter(visible).length;
  return JSON.stringify({title: document.title.slice(0,30), items, textarea: ta, editable: ce});
})()
"""


def main() -> int:
    print("alive:", bili_web.cdp_alive())
    print("login:", bili_web.js(LOGIN_PROBE))
    bili_web.js("location.href='https://www.bilibili.com/video/BV1UEnJ6WEs9'")
    for i in range(3):
        time.sleep(5)
        out = bili_web.js(VIDEO_PROBE)
        print(f"video probe {i + 1}:", out[:400])
        if "点赞" in out:
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
