"""Probe the video page comment composer (for UI-based commenting)."""
from __future__ import annotations

import json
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
  const out = {editors: [], placeholders: [], buttons: []};
  for (const el of document.querySelectorAll('[contenteditable="true"], textarea')) {
    const r = el.getBoundingClientRect();
    out.editors.push({
      tag: el.tagName, cls: (el.className || '').toString().slice(0, 50),
      x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
      ph: el.getAttribute('placeholder') || el.getAttribute('data-placeholder') || ''
    });
  }
  for (const el of document.querySelectorAll('.reply-box, .comment-send, [class*="reply"]')) {
    const t = (el.innerText || '').trim().slice(0, 30);
    if (t) out.placeholders.push({cls: (el.className || '').toString().slice(0, 40), text: t});
    if (out.placeholders.length > 6) break;
  }
  for (const el of document.querySelectorAll('div, span, button')) {
    const t = (el.innerText || '').trim();
    if (el.offsetParent && /^(发布|发送)$/.test(t)) {
      out.buttons.push({tag: el.tagName, cls: (el.className || '').toString().slice(0, 40), text: t});
    }
    if (out.buttons.length > 4) break;
  }
  return JSON.stringify(out);
})()
"""


def main() -> int:
    if not bili_web.is_video_page():
        bili_web.js("location.href='https://www.bilibili.com/video/BV1Ghpy6gE5x'; 'ok'")
        time.sleep(8)
    bili_web.js("window.scrollTo(0, document.body.scrollHeight * 0.6); 'ok'")
    time.sleep(3)
    print(bili_web.js(PROBE)[:1400])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
