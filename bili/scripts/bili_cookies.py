"""从电脑版哔哩哔哩客户端里取出登录 cookie（SESSDATA / bili_jct / buvid3）。

原理：客户端是 Electron，cookie 存在 `%APPDATA%\\bilibili\\Network\\Cookies`（Chromium 格式），
用 `Local State` 里的 DPAPI 加密密钥解出来。全程在本机，不联网、不上传。

    python scripts/bili_cookies.py            # 打印 cookie 名（不打印值）
    python scripts/bili_cookies.py --write    # 写进 dafeiyu_bili 的配置
"""
from __future__ import annotations

import base64
import ctypes
import json
import sqlite3
import sys
import time
from ctypes import wintypes
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili
QQ_ROOT = ROOT.parent / "qq"
APP = Path.home() / "AppData" / "Roaming" / "bilibili"
CFG = QQ_ROOT / "astrbot" / "data" / "plugin_data" / "dafeiyu_bili" / "config.json"
WANT = ("SESSDATA", "bili_jct", "buvid3", "DedeUserID")


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(blob: bytes) -> bytes:
    buf_in = DATA_BLOB(len(blob), ctypes.cast(ctypes.create_string_buffer(blob, len(blob)),
                                              ctypes.POINTER(ctypes.c_char)))
    buf_out = DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(buf_in), None, None, None, None, 0, ctypes.byref(buf_out))
    if not ok:
        raise RuntimeError("DPAPI 解密失败")
    try:
        return ctypes.string_at(buf_out.pbData, buf_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(buf_out.pbData)


def _aes_key() -> bytes:
    state = json.loads((APP / "Local State").read_text(encoding="utf-8"))
    enc = base64.b64decode(state["os_crypt"]["encrypted_key"])
    if enc.startswith(b"DPAPI"):
        enc = enc[5:]
    key = _dpapi(enc)
    if len(key) != 32:
        raise RuntimeError(f"密钥长度异常: {len(key)}")
    return key


def _decrypt(value: bytes, key: bytes) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if value[:3] in (b"v10", b"v11"):
        nonce, payload = value[3:15], value[15:]
        return AESGCM(key).decrypt(nonce, payload, None).decode("utf-8", "replace")
    return _dpapi(value).decode("utf-8", "replace")


def read_cookies() -> dict[str, str]:
    key = _aes_key()
    db = APP / "Network" / "Cookies"
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=10)
    out: dict[str, str] = {}
    for host, name, enc, expires in con.execute(
        "SELECT host_key, name, encrypted_value, expires_utc FROM cookies"
    ):
        if name not in WANT or name in out:
            continue
        if "bilibili" not in (host or ""):
            continue
        try:
            out[name] = _decrypt(enc, key)
        except Exception as exc:  # noqa: BLE001
            print(f"  [warn] {name} 解密失败: {exc}")
    con.close()
    return out


def main(write: bool = False) -> int:
    if not (APP / "Network" / "Cookies").exists():
        print(f"没找到客户端 cookie：{APP / 'Network' / 'Cookies'}")
        return 1
    cookies = read_cookies()
    print("取到的 cookie：")
    for name in WANT:
        val = cookies.get(name, "")
        print(f"  {name:10s} {'✔ ' + str(len(val)) + ' 字符' if val else '✘ 缺失'}")
    if not cookies.get("SESSDATA") or not cookies.get("bili_jct"):
        print("\n关键 cookie 缺失，客户端可能是未登录状态")
        return 1

    # 验证登录态
    try:
        import urllib.request

        req = urllib.request.Request(
            "https://api.bilibili.com/x/web-interface/nav",
            headers={
                "User-Agent": "Mozilla/5.0 Chrome/126",
                "Referer": "https://www.bilibili.com/",
                "Cookie": f"SESSDATA={cookies['SESSDATA']}; bili_jct={cookies.get('bili_jct','')}",
            },
        )
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=15) as resp:
            data = json.load(resp)
        info = data.get("data") or {}
        print(f"\n登录态：{'✔ ' + str(info.get('uname')) + ' Lv' + str(info.get('level')) if info.get('isLogin') else '✘ 未登录'}")
        if not info.get("isLogin"):
            return 1
    except Exception as exc:  # noqa: BLE001
        print(f"\n验证请求失败（不影响写入）: {exc}")

    if write:
        cfg = json.loads(CFG.read_text(encoding="utf-8-sig")) if CFG.exists() else {}
        cfg.update({
            "sessdata": cookies.get("SESSDATA", ""),
            "bili_jct": cookies.get("bili_jct", ""),
            "buvid3": cookies.get("buvid3", ""),
            "cookie_source": "pc-client",
            "cookie_updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        CFG.parent.mkdir(parents=True, exist_ok=True)
        CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n已写入 {CFG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--write" in sys.argv))
