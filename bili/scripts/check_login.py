"""Check whether the browser tab is still logged in after the verification prompt."""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
sys.path.insert(0, str(ROOT / "scripts"))
import bili_web  # noqa: E402

AVATAR = "(() => !!document.querySelector('.header-avatar-wrap, .bili-avatar'))()"


def main() -> int:
    print("cdp:", bili_web.cdp_alive())
    if not bili_web.cdp_alive():
        return 0
    c = bili_web.get_cookies()
    print("SESSDATA 长度:", len(c.get("SESSDATA", "")), "| bili_jct:", bool(c.get("bili_jct")))
    print("当前页:", bili_web.js("location.href"))
    print("有登录头像:", bili_web.js(AVATAR))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
