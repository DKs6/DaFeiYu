"""Post a test diary dynamic with an animated GIF sticker, verify, then delete it."""
from __future__ import annotations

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


def main() -> int:
    st = bili_sticker.pick_gif()
    print("gif:", (st or {}).get("img_src", "FAIL")[:80], "|", (st or {}).get("img_width"), "x", (st or {}).get("img_height"))
    if not st:
        return 1
    pics = [{"img_src": st["img_src"],
             "img_width": st.get("img_width") or 300,
             "img_height": st.get("img_height") or 300}]
    text = "配图测试：这条发完就删，想看看动态能不能带动图"
    r = bili_api.post_dynamic(text, pics)
    print("post code:", r.get("code"), "| msg:", str(r.get("message"))[:40])
    dyn = (r.get("data") or {}).get("dyn_id_str") or (r.get("data") or {}).get("dyn_id")
    print("dyn_id:", dyn)
    if r.get("code") == 0 and dyn:
        time.sleep(2)
        d = bili_api.del_dynamic(dyn)
        print("delete:", d.get("code"), d.get("message"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
