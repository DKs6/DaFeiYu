"""Probe the B站 web comment box + @ dropdown structure (for real mentions)."""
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
  const out = {editors: [], atLists: []};
  for (const el of document.querySelectorAll('div[contenteditable="true"], textarea')) {
    const r = el.getBoundingClientRect();
    out.editors.push({tag: el.tagName, cls: (el.className || '').toString().slice(0, 60),
                      x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
                      visible: r.width > 0 && r.height > 0});
  }
  for (const el of document.querySelectorAll('[class*="at-"], [class*="mention"], .at-dropdown, .bili-at') ) {
    out.atLists.push({cls: (el.className || '').toString().slice(0, 60), text: (el.innerText || '').slice(0, 40)});
  }
  return JSON.stringify(out);
})()
"""


def main() -> int:
    print("cdp:", bili_web.cdp_alive())
    bili_web.js("location.href='https://www.bilibili.com/video/BV1gFnw6CEse'")
    time.sleep(6)
    bili_web.js("window.scrollTo(0, document.body.scrollHeight * 0.75); 'scrolled'")
    time.sleep(3)
    print(bili_web.js(PROBE)[:900])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
