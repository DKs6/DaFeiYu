"""Dump the dynamic publishing box HTML so we can find the image-upload control."""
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

DUMP = r"""
(() => {
  const box = document.querySelector('.bili-dyn-publishing');
  if (!box) return 'no box';
  const html = box.outerHTML.replace(/\s+/g, ' ');
  return html.slice(0, 1800);
})()
"""


def main() -> int:
    bili_web.js("location.href='https://t.bilibili.com/'; 'ok'")
    time.sleep(8)
    print(bili_web.js(DUMP)[:1900])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
