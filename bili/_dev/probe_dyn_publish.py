"""Probe t.bilibili.com publish UI (editor / file input / publish button)."""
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

EDITORS = r"""
(() => JSON.stringify([...document.querySelectorAll('[contenteditable="true"], textarea')]
  .map(e => ({tag: e.tagName, cls: (e.className || '').toString().slice(0, 40),
              vis: !!e.offsetParent}))))()
"""

FILES = r"""
(() => JSON.stringify([...document.querySelectorAll('input[type=file]')]
  .map(e => ({accept: e.accept, multiple: e.multiple}))))()
"""

BUTTONS = r"""
(() => JSON.stringify([...document.querySelectorAll('button, span, div')]
  .filter(e => e.offsetParent && /^(发布|立即发布)$/.test(((e.innerText || '').trim())))
  .slice(0, 5).map(e => ({tag: e.tagName, cls: (e.className || '').toString().slice(0, 30),
                          text: (e.innerText || '').trim()}))))()
"""


def main() -> int:
    bili_web.js("location.href='https://t.bilibili.com/'; 'ok'")
    time.sleep(9)
    print("url:", bili_web.js("location.href"))
    print("title:", bili_web.js("document.title"))
    print("editors:", bili_web.js(EDITORS)[:300])
    print("fileInputs:", bili_web.js(FILES)[:200])
    print("publishBtn:", bili_web.js(BUTTONS)[:300])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
