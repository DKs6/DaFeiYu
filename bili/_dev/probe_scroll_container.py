"""Find the real scroll container on bilibili.com home."""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_web  # noqa: E402

PROBE = r"""
(() => {
  const out = [];
  for (const el of document.querySelectorAll('div, main, section')) {
    const sh = el.scrollHeight, ch = el.clientHeight;
    if (sh > ch + 300 && ch > 300) {
      out.push({tag: el.tagName, id: el.id || '', cls: (el.className || '').toString().slice(0, 50),
                sh, ch, top: Math.round(el.scrollTop)});
    }
  }
  out.sort((a, b) => b.sh - a.sh);
  return JSON.stringify({
    windowScroll: {y: Math.round(window.scrollY), h: document.documentElement.scrollHeight,
                   vh: window.innerHeight, bodyH: document.body.scrollHeight},
    containers: out.slice(0, 6),
  });
})()
"""


def main() -> int:
    print(bili_web.js(PROBE)[:1200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
