"""Dump coarse page state to locate the comment composer on bilibili.com."""
from __future__ import annotations

import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_web  # noqa: E402

PROBE = r"""
(() => {
  const q = s => document.querySelectorAll(s).length;
  const ce = [...document.querySelectorAll('[contenteditable]')].map(e => ({
    tag: e.tagName, cls: (e.className||'').toString().slice(0,50),
    ce: e.getAttribute('contenteditable'),
    r: (() => { const b = e.getBoundingClientRect(); return [Math.round(b.x), Math.round(b.y), Math.round(b.width), Math.round(b.height)]; })()
  }));
  return JSON.stringify({
    title: document.title.slice(0, 40),
    url: location.href.slice(0, 80),
    editors: ce.slice(0, 6),
    textareas: q('textarea'),
    replyBox: q('.reply-box, .comment-send, .comment-container, #comment'),
    loginWall: document.body.innerText.includes('登录'),
    bodyLen: document.body.innerText.length,
  });
})()
"""


def main() -> int:
    print("cdp:", bili_web.cdp_alive())
    print(bili_web.js(PROBE)[:1200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
