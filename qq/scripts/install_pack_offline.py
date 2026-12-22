"""Install a meme pack straight from a local zip (no WebUI, no 128 MB limit).

Used for packs bigger than the dashboard's upload cap: the archive already
contains manifest.json + memes_data.json, so unpacking into
``data/plugin_data/meme_manager/packs/<id>`` plus a registry entry is exactly
what the plugin's importer would end up with.  AstrBot must be restarted
afterwards so the plugin re-indexes.

    python scripts/install_pack_offline.py downloads/meme-packs/blue-fat-fish.zip
"""
from __future__ import annotations

import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "astrbot" / "data" / "plugin_data" / "meme_manager"
PACKS = DATA / "packs"
REGISTRY = DATA / "registry.json"


def install(src: Path) -> str:
    zf = zipfile.ZipFile(src)
    tops = {n.split("/")[0] for n in zf.namelist() if "/" in n}
    if len(tops) != 1:
        raise SystemExit(f"unexpected layout in {src.name}: {sorted(tops)[:5]}")
    top = tops.pop()
    manifest = json.loads(zf.read(f"{top}/manifest.json"))
    pack_id = manifest["id"]
    dest = PACKS / pack_id
    if dest.exists():
        print(f"  {pack_id} already present, overwriting")
    dest.mkdir(parents=True, exist_ok=True)
    count = 0
    for info in zf.infolist():
        if info.is_dir() or not info.filename.startswith(top + "/"):
            continue
        rel = info.filename[len(top) + 1:]
        if not rel:
            continue
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(zf.read(info))
        count += 1

    # memes_data.json is just {category: "when to use it"}; if the pack ships
    # without it, build it from manifest.categories so the plugin can index.
    meta = dest / "memes_data.json"
    if not meta.exists():
        cats = manifest.get("categories") or {}
        flat = {k: (v.get("description", "") if isinstance(v, dict) else str(v))
                for k, v in cats.items()}
        meta.write_text(json.dumps(flat, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  generated memes_data.json ({len(flat)} categories)")

    reg = json.loads(REGISTRY.read_text(encoding="utf-8-sig")) if REGISTRY.exists() else {"schema_version": 1, "installed_packs": []}
    packs = [p for p in reg.get("installed_packs", []) if p.get("id") != pack_id]
    packs.append({
        "id": pack_id,
        "name": manifest.get("name", pack_id),
        "version": manifest.get("version", "1.0.0"),
        "enabled": True,
        "installed_at": datetime.now(timezone.utc).isoformat(),
    })
    reg["installed_packs"] = packs
    REGISTRY.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  {pack_id}: {count} files, {len(manifest.get('categories') or {})} categories")
    return pack_id


def main(argv: list[str]) -> int:
    for arg in argv:
        src = Path(arg)
        if not src.is_absolute():
            src = ROOT / src
        print(f"[{src.name}] {src.stat().st_size/1048576:.0f} MB")
        install(src)
    reg = json.loads(REGISTRY.read_text(encoding="utf-8-sig"))
    print("installed:", [p["id"] for p in reg["installed_packs"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
