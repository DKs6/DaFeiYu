"""Reliable ADB wrapper for the MuMu emulator (device keeps flapping offline).

    python scripts/phone.py devices
    python scripts/phone.py install downloads/ADBKeyboard.apk
    python scripts/phone.py shell "pm list packages tv.danmaku.bili"
    python scripts/phone.py shot docs/shot.png
    python scripts/phone.py dump            # print ui nodes: text/desc/bounds
    python scripts/phone.py tap 540 1200
    python scripts/phone.py text "中文内容"  # via ADBKeyboard (base64 broadcast)
"""
from __future__ import annotations

import base64
import re
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ADB = r"C:\Games\MuMuPlayer\nx_main\adb.exe"
SERIAL = "emulator-5554"
CONNECT = "127.0.0.1:7555"
_resolved: str | None = None


def _run(args: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run([ADB, *args], capture_output=True, timeout=timeout)


_serial_ts: float = 0.0
SERIAL_TTL = 20.0  # 秒；这段时间内不再反复问 adb devices


def current_serial(refresh: bool = False) -> str | None:
    """返回当前真正在线的设备序列号（emulator-5554 或 127.0.0.1:7555）。"""
    global _resolved, _serial_ts
    now = time.time()
    if not refresh and _resolved and now - _serial_ts < SERIAL_TTL:
        return _resolved
    devs = _run(["devices"]).stdout.decode("utf-8", "replace")
    candidates = [line.split("\t")[0] for line in devs.splitlines() if "\tdevice" in line]
    _serial_ts = now
    if candidates:
        _resolved = next((c for c in candidates if c == SERIAL), candidates[0])
        return _resolved
    _resolved = None
    return None


def _kick_offline() -> None:
    """把卡在 offline 的设备踢活（MuMu 常见：连着但 offline）。"""
    _run(["reconnect"])
    _run(["reconnect", "offline"])
    _run(["disconnect", SERIAL])
    _run(["connect", CONNECT])


def ensure_connected(verbose: bool = False) -> None:
    """重连：先把 offline 的踢活，再 connect；还不行就重启 adb 服务。"""
    if current_serial():
        return
    _kick_offline()
    time.sleep(1.2)
    if current_serial(refresh=True):
        if verbose:
            print(f"[phone] 已重连: {current_serial()}")
        return
    _run(["kill-server"])
    _run(["start-server"])
    time.sleep(0.8)
    _run(["connect", CONNECT])
    time.sleep(1.2)
    if not current_serial(refresh=True) and verbose:
        print("[phone] 设备仍未连接（模拟器可能没开或还在开机）")


def adb(*args: str, timeout: int = 90) -> tuple[int, bytes]:
    """跑一条 adb 命令。设备不在线时**快速失败**，避免每条命令都卡几十秒。"""
    serial = current_serial()
    if serial is None:
        ensure_connected()
        serial = current_serial(refresh=True)
    if serial is None:
        return 1, b"no device (emulator offline)"

    for attempt in range(2):
        proc = _run(["-s", serial, *args], timeout=timeout)
        out = proc.stdout + proc.stderr
        if b"device offline" not in out and b"device not found" not in out:
            return proc.returncode, out
        _kick_offline()          # 掉线/offline 时先踢活再重试
        time.sleep(0.8)
        serial = current_serial(refresh=True)
        if serial is None:
            return 1, out
    return proc.returncode, out


def shell(cmd: str, timeout: int = 90) -> str:
    code, out = adb("shell", cmd, timeout=timeout)
    return out.decode("utf-8", "replace").strip()


def dump_nodes() -> list[dict]:
    shell("uiautomator dump --compressed /sdcard/ui.xml")
    code, out = adb("shell", "cat /sdcard/ui.xml")
    xml = out.decode("utf-8", "replace")
    nodes = []
    for m in re.finditer(r'<node ([^>]+?)/?>', xml):
        attrs = dict(re.findall(r'(\w[\w-]*)="([^"]*)"', m.group(1)))
        if not attrs:
            continue
        bounds = re.findall(r"\d+", attrs.get("bounds", ""))
        if len(bounds) != 4:
            continue
        x1, y1, x2, y2 = map(int, bounds)
        nodes.append({
            "text": attrs.get("text", ""),
            "desc": attrs.get("content-desc", ""),
            "cls": attrs.get("class", ""),
            "clickable": attrs.get("clickable") == "true",
            "bounds": (x1, y1, x2, y2),
            "center": ((x1 + x2) // 2, (y1 + y2) // 2),
        })
    return nodes


def tap(x: int, y: int) -> None:
    shell(f"input tap {x} {y}")


_design_scale: float | None = None


def design_scale() -> float:
    """屏幕分辨率相对 1080x1920 的缩放（MuMu 改成 720p 后，写死的坐标都要乘它）。"""
    global _design_scale
    if _design_scale is not None:
        return _design_scale
    try:
        out = shell("wm size")
        m = re.search(r"(\d+)x(\d+)", out or "")
        width = int(m.group(1)) if m else 1080
        _design_scale = round(width / 1080.0, 4)
    except Exception:  # noqa: BLE001
        _design_scale = 1.0
    return _design_scale


def tap_design(x: int, y: int) -> None:
    """按 1080x1920 设计稿坐标点击，自动按当前分辨率缩放。"""
    s = design_scale()
    tap(int(x * s), int(y * s))


def swipe_design(x1: int, y1: int, x2: int, y2: int, ms: int = 300) -> None:
    s = design_scale()
    shell(f"input swipe {int(x1 * s)} {int(y1 * s)} {int(x2 * s)} {int(y2 * s)} {ms}")


ADB_IME = "com.android.adbkeyboard/.AdbIME"


def ensure_adb_ime(verbose: bool = False) -> None:
    """确保当前输入法是 ADBKeyboard。

    不然 `ADB_INPUT_B64` 广播会被忽略——表现就是"只插入了 @，正文一个字都没进去"。
    """
    try:
        cur = shell("settings get secure default_input_method")
        if "adbkeyboard" in (cur or "").lower():
            return
        if verbose:
            print(f"[phone] 输入法不是 ADBKeyboard（当前 {cur}），正在切换")
        shell(f"ime enable {ADB_IME}")
        shell(f"ime set {ADB_IME}")
        time.sleep(0.5)
        if verbose:
            print("[phone] 输入法 ->", shell("settings get secure default_input_method"))
    except Exception as exc:  # noqa: BLE001
        if verbose:
            print(f"[phone] 切换输入法失败: {exc}")


def type_text(text: str) -> None:
    ensure_adb_ime()
    b64 = base64.b64encode(text.encode("utf-8")).decode()
    shell(f"am broadcast -a ADB_INPUT_B64 --es msg '{b64}'")


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    cmd, rest = argv[0], argv[1:]
    if cmd == "devices":
        print(_run(["devices"]).stdout.decode("utf-8", "replace"))
    elif cmd == "install":
        code, out = adb("install", "-r", rest[0], timeout=180)
        print(out.decode("utf-8", "replace"))
    elif cmd == "shell":
        print(shell(" ".join(rest)))
    elif cmd == "shot":
        code, out = adb("exec-out", "screencap", "-p", timeout=120)
        Path(rest[0]).write_bytes(out)
        print(f"{rest[0]} {len(out)} bytes")
    elif cmd == "dump":
        for n in dump_nodes():
            if n["text"] or n["desc"]:
                print(f'{n["cls"].split(".")[-1]:14s} {n["bounds"]} '
                      f'{"C" if n["clickable"] else " "} text={n["text"][:24]!r} desc={n["desc"][:24]!r}')
    elif cmd == "tap":
        tap(int(rest[0]), int(rest[1]))
        print("tapped")
    elif cmd == "text":
        type_text(rest[0])
        print("typed")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
