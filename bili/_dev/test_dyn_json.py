"""Post a dynamic with image using the JSON-body shape the web client uses."""
from __future__ import annotations

import json
import sys
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bili_api  # noqa: E402
import bili_sticker  # noqa: E402


def send(text: str, pics: list[dict] | None) -> dict:
    dyn = {
        "content": {"contents": [{"raw_text": text, "type": 1, "biz_id": ""}]},
        "scene": 1,
        "meta": {"app_meta": {"from": "create.dynamic.web", "mobi_app": "web"}},
        "attach_card": None,
    }
    if pics:
        dyn["pics"] = pics
    csrf = bili_api.cookies()["bili_jct"]
    body = json.dumps({"dyn_req": dyn}, ensure_ascii=False).encode()
    req = urllib.request.Request(
        f"https://api.bilibili.com/x/dynamic/feed/create/dyn?csrf={csrf}",
        data=body, method="POST",
        headers={"User-Agent": bili_api.UA, "Referer": "https://t.bilibili.com/",
                 "Origin": "https://t.bilibili.com",
                 "Cookie": bili_api._cookie_header(),
                 "Content-Type": "application/json"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=30) as resp:
        return json.load(resp)


def main() -> int:
    st = bili_sticker.pick()
    if not st:
        print("没有表情")
        return 1
    pics = [{"img_src": st["img_src"], "img_width": st.get("img_width") or 480,
             "img_height": st.get("img_height") or 480}]
    r = send("静态配图测试（马上删）", pics)
    print("code:", r.get("code"), "| msg:", str(r.get("message"))[:40])
    did = (r.get("data") or {}).get("dyn_id_str")
    if did:
        print("dyn_id:", did)
        print("delete:", bili_api.del_dynamic(did).get("code"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
