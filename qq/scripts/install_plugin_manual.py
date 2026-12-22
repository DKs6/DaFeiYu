"""Install a market plugin by hand (download zip -> extract into data/plugins).

AstrBot's own installer uses tempfile.TemporaryDirectory, whose cleanup calls
chmod; the DSH sandbox denies chmod, so the in-app installer cannot run here.
Extracting the release zip directly avoids that path entirely. Outside the
sandbox the normal WebUI install works.

    python scripts/install_plugin_manual.py meme_manager
"""
from __future__ import annotations

import io
import json
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash import call  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ROOT / "astrbot" / "data" / "plugins"


def find(plugin_id: str) -> tuple[str, dict]:
    data = call("GET", "/api/v1/plugins/market").get("data") or {}
    if plugin_id in data:
        return plugin_id, data[plugin_id]
    for key, val in data.items():
        if isinstance(val, dict) and val.get("name") == plugin_id:
            return key, val
    raise SystemExit(f"not in market: {plugin_id}")


def main(plugin_id: str) -> int:
    key, entry = find(plugin_id)
    name = entry.get("name") or plugin_id
    url = entry.get("download_url")
    print(f"{entry.get('display_name')} v{entry.get('version')} -> {url}")
    if not url:
        raise SystemExit("market entry has no download_url")

    req = urllib.request.Request(url, headers={"User-Agent": "dafeiyu-setup"})
    with urllib.request.urlopen(req, timeout=180) as r:
        blob = r.read()
    print(f"downloaded {len(blob)/1024:.0f} KB")

    zf = zipfile.ZipFile(io.BytesIO(blob))
    names = zf.namelist()
    prefix = names[0].split("/")[0] + "/" if names and "/" in names[0] else ""
    dest = PLUGINS / name
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    count = 0
    for member in zf.infolist():
        if member.is_dir():
            continue
        rel = member.filename[len(prefix):] if prefix and member.filename.startswith(prefix) else member.filename
        if not rel:
            continue
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(zf.read(member))
        count += 1
    print(f"extracted {count} files -> {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
