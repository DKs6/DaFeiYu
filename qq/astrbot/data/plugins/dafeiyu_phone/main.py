"""弗洛洛的手机：用 ADB 操作 MuMu 里的B站。

命令（管理员）：
    /手机            看连接状态
    /手机截图        截一张当前屏幕，发到当前会话
    /打开视频 BVxxx  用深链在B站 App 里打开视频，停 8 秒后截图发回来
    /回桌面          按 Home

ADB 走 MuMu 自带的 adb（C:\\Games\\MuMuPlayer\\nx_main\\adb.exe），设备一般是
emulator-5554；掉线时先 `adb connect 127.0.0.1:7555` 再重试。
"""
from __future__ import annotations

import asyncio
import subprocess
import time
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import Image
from astrbot.api.star import Context, Star
from astrbot.core.utils.astrbot_path import get_astrbot_temp_path

ADB = r"C:\Games\MuMuPlayer\nx_main\adb.exe"
SERIAL = "emulator-5554"
BILI_PKG = "tv.danmaku.bili"


def adb(*args: str, timeout: int = 25) -> tuple[int, str]:
    """Run an adb command, reconnecting once if the device is offline."""
    for attempt in range(2):
        proc = subprocess.run([ADB, "-s", SERIAL, *args], capture_output=True, timeout=timeout)
        out = (proc.stdout + proc.stderr).decode("utf-8", "replace").strip()
        if "device offline" not in out and "not found" not in out:
            return proc.returncode, out
        subprocess.run([ADB, "reconnect", "offline"], capture_output=True, timeout=20)
        subprocess.run([ADB, "connect", "127.0.0.1:7555"], capture_output=True, timeout=20)
        time.sleep(3)
    return proc.returncode, out


class Phone(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}

    async def _shot(self) -> Path | None:
        path = Path(get_astrbot_temp_path()) / f"phone_{int(time.time())}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        code, out = await asyncio.to_thread(
            lambda: subprocess.run([ADB, "-s", SERIAL, "exec-out", "screencap", "-p"],
                                   capture_output=True, timeout=30)
        )
        if code != 0 or not out:
            logger.error(f"[phone] 截图失败: {out[:200]!r}")
            return None
        path.write_bytes(out)
        return path

    @filter.command("手机")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def status(self, event: AstrMessageEvent):
        """看看模拟器连没连上"""
        code, out = await asyncio.to_thread(adb, "shell", "getprop", "ro.build.version.release")
        code2, pkg = await asyncio.to_thread(adb, "shell", "pm", "list", "packages", BILI_PKG)
        yield event.plain_result(
            f"Android: {out or '未知'}\nB站: {'已安装' if BILI_PKG in pkg else '没装'}"
        )

    @filter.command("手机截图")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def shot(self, event: AstrMessageEvent):
        """截当前屏幕"""
        path = await self._shot()
        if not path:
            yield event.plain_result("截图失败，模拟器可能掉线了。")
            return
        yield event.chain_result([Image.fromFileSystem(str(path))])

    @filter.command("打开视频")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def open_video(self, event: AstrMessageEvent, bvid: str = ""):
        """在B站 App 里打开指定视频并截图，例如 /打开视频 BV1UEnJ6WEs9"""
        bvid = (bvid or "").strip()
        if not bvid.startswith("BV"):
            yield event.plain_result("用法：/打开视频 BV1xx411c7mD")
            return
        url = f"bilibili://video/{bvid}"
        await asyncio.to_thread(adb, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url)
        await asyncio.sleep(9)
        path = await self._shot()
        if not path:
            yield event.plain_result("打开了，但截图失败。")
            return
        yield event.chain_result([Image.fromFileSystem(str(path))])

    @filter.command("回桌面")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def home(self, event: AstrMessageEvent):
        """按 Home 回桌面"""
        await asyncio.to_thread(adb, "shell", "input", "keyevent", "KEYCODE_HOME")
        yield event.plain_result("回桌面了。")
