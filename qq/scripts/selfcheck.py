"""大肥鱼自检：一条命令看清哪一步没通。

    python scripts/selfcheck.py
"""
from __future__ import annotations

import json
import socket
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
BOT = ROOT / "astrbot"
CFG = BOT / "data" / "cmd_config.json"
DB = BOT / "data" / "data_v4.db"
NAP = ROOT / "napcat"
QQ_DEFAULT = Path(r"C:\Program Files\Tencent\QQNT")

OK, BAD, WARN = "[OK]  ", "[FAIL]", "[WARN]"
problems: list[str] = []


def line(tag: str, text: str) -> None:
    print(f"{tag} {text}")


def tcp_open(port: int, host: str = "127.0.0.1") -> bool:
    s = socket.socket()
    s.settimeout(1.5)
    try:
        return s.connect_ex((host, port)) == 0
    finally:
        s.close()


def main() -> int:
    print("=" * 52)
    print(" 大肥鱼自检")
    print("=" * 52)

    py = BOT / ".venv" / "Scripts" / "python.exe"
    if py.exists():
        line(OK, f"AstrBot 虚拟环境: {py}")
    else:
        line(BAD, "AstrBot 虚拟环境不存在（astrbot\\.venv）")
        problems.append("运行 scripts/install_astrbot.ps1 重装 AstrBot")

    cfg = {}
    if CFG.exists():
        cfg = json.loads(CFG.read_text(encoding="utf-8-sig"))
        line(OK, "已找到配置文件 data/cmd_config.json")
    else:
        line(BAD, "缺少 data/cmd_config.json（AstrBot 没初始化）")
        problems.append("先运行一次 astrbot run 生成配置")

    # 平台
    platforms = cfg.get("platform") or []
    qq = next((p for p in platforms if p.get("type") == "aiocqhttp"), None)
    if qq and qq.get("enable"):
        line(OK, f"QQ 适配器已启用，反向 WS 端口 {qq.get('ws_reverse_port')}")
    else:
        line(BAD, "QQ 适配器未启用")
        problems.append("运行 scripts/configure_astrbot.py 重新写配置")

    # 服务商
    providers = cfg.get("provider") or []
    sources = {s.get("id"): s for s in (cfg.get("provider_sources") or [])}
    prov = providers[0] if providers else {}
    src = sources.get(prov.get("provider_source_id"), {})
    has_key = bool(src.get("key"))
    if prov.get("enable") and has_key:
        line(OK, f"模型: {prov.get('model')} @ {src.get('api_base')}（已填 Key）")
    else:
        line(BAD, "模型没配好：缺 DeepSeek API Key")
        problems.append("双击 设置APIKey.bat 填入 sk- 开头的 Key")

    # 人格
    if DB.exists():
        con = sqlite3.connect(DB)
        row = con.execute("select persona_id, length(system_prompt) from personas "
                          "where persona_id = 'dafeiyu'").fetchone()
        con.close()
        if row:
            line(OK, f"人格「{row[0]}」已入库（{row[1]} 字）")
        else:
            line(BAD, "数据库里没有人格 dafeiyu")
            problems.append("运行 scripts/configure_astrbot.py 重建人格")
    else:
        line(BAD, "缺少 data/data_v4.db")

    # 端口
    dash_port = int((cfg.get("dashboard") or {}).get("port") or 6185)
    if tcp_open(dash_port):
        line(OK, f"AstrBot 控制台在跑: http://127.0.0.1:{dash_port}")
        try:
            body = json.dumps({"username": (cfg.get("dashboard") or {}).get("username", "astrbot"),
                               "password": "DaFeiYu2026"}).encode()
            req = urllib.request.Request(f"http://127.0.0.1:{dash_port}/api/auth/login", data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as r:
                ok = r.status == 200
            line(OK if ok else WARN, "控制台登录测试通过" if ok else "控制台登录测试未通过（密码被改过？）")
        except urllib.error.HTTPError as exc:
            line(WARN, f"控制台登录返回 HTTP {exc.code}（密码可能被改过）")
        except Exception as exc:  # noqa: BLE001
            line(WARN, f"控制台登录测试失败: {exc}")
    else:
        line(WARN, "AstrBot 没在跑（双击 启动QQ大肥鱼.bat）")

    if tcp_open(int(qq.get("ws_reverse_port") or 6199)) if qq else False:
        line(OK, "OneBot 反向 WS 端口 6199 已监听")
    else:
        line(WARN, "6199 未监听（AstrBot 没启动，或适配器没起来）")

    # NapCat
    boot = NAP / "NapCatWinBootMain.exe"
    hook = NAP / "NapCatWinBootHook.dll"
    if boot.exists() and hook.exists():
        patched = b"--disable-gpu" in boot.read_bytes()
        line(OK, f"NapCat 已就绪{'（已加 --disable-gpu 适配）' if patched else ''}")
    else:
        line(BAD, "NapCat 文件不完整（napcat\\NapCatWinBootMain.exe）")
        problems.append("重新解压 downloads\\NapCat.Shell.zip 到 napcat\\")

    qqexe = QQ_DEFAULT / "QQ.exe"
    if qqexe.exists():
        ver = ""
        vcfg = QQ_DEFAULT / "versions" / "config.json"
        if vcfg.exists():
            try:
                ver = json.loads(vcfg.read_text(encoding="utf-8-sig")).get("curVersion", "")
            except Exception:  # noqa: BLE001
                pass
        line(OK, f"本机 QQ: {qqexe} {ver}")
    else:
        line(BAD, "没找到 QQ（C:\\Program Files\\Tencent\\QQNT\\QQ.exe）")
        problems.append("装一个 QQ：https://im.qq.com/pcqq")

    print("-" * 52)
    if problems:
        print("还需要做：")
        for p in problems:
            print("  -", p)
        return 1
    print("一切就绪：双击 启动QQ大肥鱼.bat，然后扫码登录 QQ。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
