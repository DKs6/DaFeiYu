"""Download every remaining meme pack through gh-proxy and install it locally.

For each pack: fetch the repo archive (fast mirror), then install by unpacking
straight into meme_manager's packs dir + registry (no dashboard upload, so no
128 MB body limit).  If a pack lacks memes_data.json, fall back to the plugin's
own import API.

    python scripts/fetch_meme_packs.py            # all remaining
    python scripts/fetch_meme_packs.py atri kipfel
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "downloads" / "meme-packs"
MIRROR = "https://gh-proxy.com/"

# name -> (repo, ref)
PACKS: dict[str, tuple[str, str]] = {
    "seio-stickers": ("anka-afk/seio-stickers", "v2026.09.0"),
    "atri": ("anka-afk/atri-meme-pack", "v1.0.0"),
    "congyu": ("anka-afk/congyu-meme-pack", "v1.0.0"),
    "juxueli": ("anka-afk/juxueli-meme-pack", "v1.0.0"),
    "laffey2": ("anka-afk/laffey2-meme-pack", "v1.0.0"),
    "clover-days": ("anka-afk/clover-days-meme-pack", "v1.0.0"),
    "ddzs-semantic": ("DDZS987/astrbot-meme-pack-semantic-01", "v1.1.0"),
    "yctf-taffy": ("flybode/yctf-taffy-meme-pack", "main"),
    "kipfel": ("momo-OwO-qwq/astrbot-meme-pack-kipfel", "master"),
}


def download(name: str) -> Path | None:
    repo, ref = PACKS[name]
    dest = OUT / f"{name}.zip"
    if dest.exists() and dest.stat().st_size > 1024 * 1024:
        print(f"  [{name}] cached {dest.stat().st_size/1048576:.0f} MB")
        return dest
    url = f"{MIRROR}https://github.com/{repo}/archive/refs/{'heads' if ref in ('main', 'master') else 'tags'}/{ref}.zip"
    t0 = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "dafeiyu"})
        with urllib.request.urlopen(req, timeout=600) as r, open(dest, "wb") as fh:
            while chunk := r.read(1 << 20):
                fh.write(chunk)
        print(f"  [{name}] {dest.stat().st_size/1048576:.0f} MB in {time.time()-t0:.0f}s")
        return dest
    except Exception as exc:  # noqa: BLE001
        print(f"  [{name}] FAIL {exc}")
        return None


def has_metadata(zip_path: Path) -> bool:
    try:
        names = zipfile.ZipFile(zip_path).namelist()
    except Exception:  # noqa: BLE001
        return False
    return any(n.endswith("/memes_data.json") for n in names)


def install(name: str, zip_path: Path) -> bool:
    if has_metadata(zip_path):
        from install_pack_offline import install as offline_install
        try:
            offline_install(zip_path)
            return True
        except Exception as exc:  # noqa: BLE001
            print(f"    offline install failed: {exc}")
    # no bundled metadata -> let the plugin build it
    import subprocess
    py = ROOT / "astrbot" / ".venv" / "Scripts" / "python.exe"
    res = subprocess.run([str(py), "-u", str(ROOT / "scripts" / "import_meme_pack.py"), str(zip_path)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (res.stdout or "").strip().splitlines()
    ok = any('"pack_id"' in line or "导入成功" in line for line in out)
    print("    " + (out[-1] if out else (res.stderr or "")[-200:]))
    return ok


def main(names: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    todo = names or [n for n in PACKS if not (OUT / f"{n}.zip").exists()]
    print(f"{len(todo)} packs: {todo}\n")

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = dict(zip(todo, pool.map(download, todo)))

    print("\ninstalling ...")
    ok = 0
    for name in todo:
        path = results.get(name)
        if not path:
            continue
        print(f"[{name}]")
        if install(name, path):
            ok += 1

    reg = ROOT / "astrbot/data/plugin_data/meme_manager/registry.json"
    if reg.exists():
        data = json.loads(reg.read_text(encoding="utf-8-sig"))
        print("\nregistry:", [p["id"] for p in data["installed_packs"]])
    print(f"done: {ok}/{len(todo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
