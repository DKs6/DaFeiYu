"""把B站 Cookie 写进 dafeiyu_bili 的配置，并当场验证登录状态。

    python scripts/set_bili_cookie.py

Cookie 从浏览器拿：登录 B 站 → F12 → Application → Cookies → bilibili.com，
复制 SESSDATA / bili_jct / buvid3 三个值。
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
CFG = QQ_ROOT / "astrbot" / "data" / "plugin_data" / "dafeiyu_bili" / "config.json"


def nav(sessdata: str, bili_jct: str, buvid3: str) -> dict:
    cookie = f"SESSDATA={sessdata}; bili_jct={bili_jct}; buvid3={buvid3}"
    req = urllib.request.Request(
        "https://api.bilibili.com/x/web-interface/nav",
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126",
                 "Referer": "https://www.bilibili.com/", "Cookie": cookie},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def main() -> int:
    if not CFG.exists():
        CFG.parent.mkdir(parents=True, exist_ok=True)
        CFG.write_text("{}", encoding="utf-8")
    cfg = json.loads(CFG.read_text(encoding="utf-8-sig") or "{}")

    print("=" * 56)
    print(" 写入B站 Cookie（只存本机，不会外发）")
    print(" 浏览器：登录B站 → F12 → Application → Cookies → bilibili.com")
    print("=" * 56)
    sessdata = input("SESSDATA: ").strip()
    bili_jct = input("bili_jct : ").strip()
    buvid3 = input("buvid3   : ").strip()
    if not (sessdata and bili_jct):
        print("SESSDATA / bili_jct 不能空")
        return 1

    print("\n验证登录状态 ...")
    try:
        data = nav(sessdata, bili_jct, buvid3 or "")
    except Exception as exc:  # noqa: BLE001
        print(f"请求失败: {exc}")
        return 1
    info = data.get("data") or {}
    if data.get("code") != 0 or not info.get("isLogin"):
        print(f"没登录成功（code={data.get('code')}，message={data.get('message')}），Cookie 可能过期或被风控")
        return 1
    print(f"登录成功：{info.get('uname')}  Lv{info.get('level')}  "
          f"{'已转正' if info.get('level', 0) >= 1 else '未转正（评论区可能发不了）'}")

    ans = input("\n开启「自动发评论」吗？(y/N): ").strip().lower()
    cfg.update({
        "sessdata": sessdata,
        "bili_jct": bili_jct,
        "buvid3": buvid3,
        "post_comment": ans == "y",
    })
    ans2 = input("开启「自动发动态」吗？(y/N): ").strip().lower()
    cfg["post_dynamic"] = ans2 == "y"
    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已写入 {CFG}")
    print(f"post_comment={cfg['post_comment']}  post_dynamic={cfg['post_dynamic']}")
    print("重启 AstrBot 后生效（重启AstrBot.bat）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
