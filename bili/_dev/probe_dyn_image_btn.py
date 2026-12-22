"""Click the image button on the dynamic editor and see whether a file input appears."""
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

INSPECT = r"""
(() => JSON.stringify({
  fileInputs: [...document.querySelectorAll('input[type=file]')].map(e => ({
     accept: e.accept, multiple: e.multiple, hidden: !e.offsetParent
  })),
  icons: [...document.querySelectorAll('span, div, i')]
     .filter(e => e.offsetParent && /图片|image|pic/i.test(
        ((e.className || '').toString() + (e.getAttribute('aria-label') || ''))))
     .slice(0, 6)
     .map(e => ({tag: e.tagName, cls: (e.className || '').toString().slice(0, 60)}))
}))()
"""


def main() -> int:
    print("before:", bili_web.js(INSPECT)[:400])
    # 点一下编辑器里的“图片”图标
    clicked = bili_web.js(r"""
    (() => {
      const cands = [...document.querySelectorAll('span, div, i, svg')].filter(e =>
        e.offsetParent && /图片|image|pic|picture/i.test(
          ((e.className || '').toString() + ' ' + (e.getAttribute('aria-label') || '') + ' ' +
           (e.getAttribute('data-tooltip') || ''))));
      if (!cands.length) return 'no icon found';
      cands[0].click();
      return 'clicked ' + (cands[0].className || '').toString().slice(0, 40);
    })()
    """)
    print("click:", clicked)
    time.sleep(2)
    print("after:", bili_web.js(INSPECT)[:500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
