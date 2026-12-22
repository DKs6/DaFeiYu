"""看 nju 镜像的 302 到底跳去哪。"""
from __future__ import annotations

import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        print(f"  {code} -> {newurl}")
        return None


def main() -> int:
    url = "https://mirrors.nju.edu.cn/pytorch/whl/cu126/torch/"
    opener = urllib.request.build_opener(NoRedirect)
    try:
        opener.open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20)
    except Exception as exc:  # noqa: BLE001
        print("结束:", str(exc)[:120])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
