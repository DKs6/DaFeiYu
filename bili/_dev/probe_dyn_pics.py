"""Probe dyn_req shapes for a dynamic with images."""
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
import bili_api  # noqa: E402
import bili_sticker  # noqa: E402


def send(dyn: dict, label: str) -> None:
    try:
        r = bili_api._open("https://api.bilibili.com/x/dynamic/feed/create/dyn",
                           {"dyn_req": json.dumps(dyn, ensure_ascii=False),
                            "csrf": bili_api.cookies()["bili_jct"]})
        code = r.get("code")
        print(f"{label:28s} → code={code} msg={str(r.get('message'))[:40]}")
        dyn_id = (r.get("data") or {}).get("dyn_id_str") or (r.get("data") or {}).get("dyn_id")
        if code == 0 and dyn_id:
            print("   删除:", bili_api.del_dynamic(dyn_id).get("code"))
    except Exception as exc:  # noqa: BLE001
        print(f"{label:28s} → EXC {exc}")


def main() -> int:
    st = bili_sticker.pick_gif()
    if not st:
        return 1
    pic = {"img_src": st["img_src"], "img_width": st.get("img_width") or 300,
           "img_height": st.get("img_height") or 300}
    text = "带图测试"
    content = {"contents": [{"raw_text": text, "type": 1, "biz_id": ""}]}
    meta = {"app_meta": {"from": "create.dyn"}}

    send({"content": content, "pics": [pic], "scene": 1, "meta": meta}, "pics + scene1")
    send({"content": content, "pics": [pic], "scene": 1, "type": 1, "meta": meta}, "+type1")
    send({"content": {**content, "title": ""}, "pics": [pic], "scene": 1, "meta": meta}, "+title")
    send({"content": content, "pics": [{**pic, "img_size": 12345}], "scene": 1, "meta": meta}, "+img_size")
    send({"content": content, "pics": [pic], "scene": 1,
          "meta": {"app_meta": {"from": "create.dyn", "mime_type": "image/png"}}}, "+mime")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
