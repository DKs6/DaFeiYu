"""Print the assets of a GitHub release.

    python scripts/gh_release.py RVC-Boss/GPT-SoVITS
"""
from __future__ import annotations

import json
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(repo: str) -> int:
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                 headers={"User-Agent": "dafeiyu"})
    data = json.load(urllib.request.urlopen(req, timeout=40))
    print(f"{repo} -> {data['tag_name']} ({data['published_at']})")
    for asset in data.get("assets", []):
        print(f"  {asset['name']:60s} {asset['size']/1048576:8.1f} MB")
        print(f"    {asset['browser_download_url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
