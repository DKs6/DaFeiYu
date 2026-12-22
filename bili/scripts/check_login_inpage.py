"""Ask the page itself whether it's logged in (uses the browser's real cookies)."""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_web  # noqa: E402

JS = r"""
(async () => {
  try {
    const r = await fetch('https://api.bilibili.com/x/web-interface/nav', {credentials: 'include'});
    const j = await r.json();
    return JSON.stringify({code: j.code, isLogin: (j.data || {}).isLogin,
                           uname: (j.data || {}).uname, level: (j.data || {}).level});
  } catch (e) { return 'ERR ' + e; }
})()
"""


def main() -> int:
    print(bili_web.js(JS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
