"""学习插件：让她能查资料、自己搭一个插件骨架。

她有两个工具：
- plugin_guide()                读《AstrBot 插件速查》，学怎么写
- plugin_scaffold(name, purpose) 在 data/plugins/ 下生成一个能跑的插件骨架

外加两个命令：/学写插件（把速查看一遍）、/我的插件（列出她写过的）
"""
from __future__ import annotations

import re
import subprocess
import threading
import time
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star
from astrbot.core.utils.astrbot_path import get_astrbot_data_path

QQ_ROOT = Path(__file__).resolve().parents[4]
GUIDE = QQ_ROOT / "skills" / "astrbot-plugin-guide.md"
PLUGINS_DIR = Path(get_astrbot_data_path()) / "plugins"
RESTART_BAT = QQ_ROOT / "重启AstrBot.bat"
RESTART_COOLDOWN = 300  # 秒，防止她把自己重启成循环

TEMPLATE = '''"""%(desc)s

由大肥鱼自己生成（%(ts)s）。改完记得重启 AstrBot。
"""
from __future__ import annotations

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star


class %(cls)s(Star):
    def __init__(self, context: Context, config: dict | None = None):
        super().__init__(context)
        self.config = config or {}

    @filter.command("%(cmd)s")
    async def hello(self, event: AstrMessageEvent):
        """%(desc)s"""
        logger.info("[%(name)s] 被调用了")
        yield event.plain_result("我在，插件通了。")
'''

META = """name: %(name)s
desc: %(desc)s
version: 0.1.0
author: 大肥鱼
"""


class Learn(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}
        self._last_restart = 0.0
        self._pending_restart: tuple[float, str] | None = None

    # ---------- 重启（让新写的插件生效） ----------
    def _restart_later(self, delay: float = 4.0) -> bool:
        """延迟几秒后调 重启AstrBot.bat（它自己会 taskkill + 重新拉起）。"""
        if not RESTART_BAT.exists():
            logger.warning(f"[learn] 找不到重启脚本: {RESTART_BAT}")
            return False

        def _run() -> None:
            time.sleep(delay)
            try:
                subprocess.Popen(
                    ["cmd", "/c", "start", "", str(RESTART_BAT)],
                    cwd=str(QQ_ROOT),
                    creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                logger.info("[learn] 已拉起重启脚本")
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[learn] 重启失败: {exc}")

        threading.Thread(target=_run, daemon=True).start()
        self._last_restart = time.time()
        return True

    @filter.llm_tool(name="restart_astrbot")
    async def restart_tool(self, event: AstrMessageEvent, reason: str = ""):
        """申请重启 AstrBot（让你新改的插件生效）。会先问主人，主人点头才真的重启。

        什么时候用：你刚用 plugin_scaffold 建了插件并写完了代码、或者改了别的插件，
        需要重启才能加载时。

        Args:
            reason(string): 为什么要重启，一句话
        """
        if time.time() - self._last_restart < RESTART_COOLDOWN:
            left = int((RESTART_COOLDOWN - (time.time() - self._last_restart)) / 60) + 1
            yield event.plain_result(f"刚重启过，再等 {left} 分钟吧")
            return
        if self._pending_restart:
            yield event.plain_result("已经在等主人确认了，别催")
            return
        self._pending_restart = (time.time(), reason[:80] or "想让新插件生效")
        logger.info(f"[learn] 她申请重启，等确认：{reason[:60]}")
        yield event.plain_result(
            f"我想重启一下（{reason[:40] or '让新插件生效'}），会断线十几秒。\n"
            "主人同意就发 /确认重启，算了就发 /取消重启")

    @filter.command("确认重启")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def confirm_restart(self, event: AstrMessageEvent):
        """同意她的重启申请"""
        if not self._pending_restart:
            yield event.plain_result("现在没有等她申请的重启。要直接重启用 /重启机器人")
            return
        ts, reason = self._pending_restart
        if time.time() - ts > 1800:
            self._pending_restart = None
            yield event.plain_result("那次申请太久了，已经作废。要重启就用 /重启机器人")
            return
        self._pending_restart = None
        ok = self._restart_later(3.0)
        yield event.plain_result(
            ("好，重启中（原因：" + reason + "），十几秒后回来") if ok else "找不到重启脚本。")

    @filter.command("取消重启")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def cancel_restart(self, event: AstrMessageEvent):
        """驳回她的重启申请"""
        had = self._pending_restart is not None
        self._pending_restart = None
        yield event.plain_result("行，那不重启了。" if had else "本来就没有待确认的重启。")

    @filter.command("重启机器人")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def restart_cmd(self, event: AstrMessageEvent):
        """手动重启（改了插件之后用）"""
        ok = self._restart_later(3.0)
        yield event.plain_result("重启中，十几秒后回来。" if ok else "找不到重启脚本。")

    # ---------- 资料 ----------
    def _guide(self) -> str:
        try:
            return GUIDE.read_text(encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            return f"速查读不到：{exc}"

    @filter.llm_tool(name="plugin_guide")
    async def plugin_guide(self, event: AstrMessageEvent):
        """查《AstrBot 插件速查》。想学怎么写插件、忘了某个装饰器怎么用的时候调用。

        注意：这是给你自己看的资料，只作为工具结果返回，不会发到聊天里。
        """
        import asyncio

        text = await asyncio.to_thread(self._guide)
        # 返回 str = 只进模型上下文；yield 才会发到聊天。别把整篇笔记糊到主人脸上。
        return text[:4000]

    # ---------- 搭骨架 ----------
    def _scaffold(self, name: str, purpose: str) -> tuple[bool, str]:
        name = re.sub(r"[^a-zA-Z0-9_]", "_", (name or "").strip())[:40]
        if not name:
            return False, "名字不合法"
        if not name.startswith("dafeiyu_"):
            name = "dafeiyu_" + name
        target = PLUGINS_DIR / name
        if target.exists():
            return False, f"{name} 已经存在了"
        target.mkdir(parents=True, exist_ok=True)
        cls = "".join(p.capitalize() for p in name.split("_"))
        cmd = name.replace("dafeiyu_", "") or "hi"
        ts = time.strftime("%Y-%m-%d %H:%M")
        (target / "main.py").write_text(
            TEMPLATE % {"desc": purpose[:80], "ts": ts, "cls": cls, "cmd": cmd, "name": name},
            encoding="utf-8")
        (target / "metadata.yaml").write_text(
            META % {"name": name, "desc": purpose[:80]}, encoding="utf-8")
        logger.info(f"[learn] 生成了插件骨架 {target}")
        return True, str(target)

    @filter.llm_tool(name="plugin_scaffold")
    async def plugin_scaffold(self, event: AstrMessageEvent, name: str, purpose: str):
        """给自己搭一个新插件的骨架（写文件到 plugins 目录），之后可以继续往里填代码。

        只有真的想动手写插件时才用；先说清这个插件要干什么。

        Args:
            name(string): 插件名，英文小写加下划线，比如 weather
            purpose(string): 这插件要做什么，一句话
        """
        import asyncio

        ok, msg = await asyncio.to_thread(self._scaffold, name, purpose)
        # 返回 str：只给模型当工具结果（里面有路径，它好接着写），不往聊天里发
        if ok:
            logger.info(f"[learn] 生成骨架 {msg}")
            return (f"骨架已生成：{msg}\n"
                    f"- main.py 里有一个能跑的命令，往里面填逻辑即可\n"
                    f"- 写完后调用 restart_astrbot 申请重启，主人确认后才生效")
        return f"没搭成：{msg}"

    # ---------- 命令 ----------
    @filter.command("学写插件")
    async def show_guide(self, event: AstrMessageEvent):
        """把插件速查念一遍"""
        import asyncio

        text = await asyncio.to_thread(self._guide)
        yield event.plain_result(text[:3000])

    @filter.command("我的插件")
    async def my_plugins(self, event: AstrMessageEvent):
        """看看她自己写过哪些插件"""
        import asyncio

        def _list() -> list[str]:
            if not PLUGINS_DIR.exists():
                return []
            return sorted(p.name for p in PLUGINS_DIR.iterdir()
                          if p.is_dir() and p.name.startswith("dafeiyu_"))

        names = await asyncio.to_thread(_list)
        yield event.plain_result("她名下的插件：\n" + "\n".join(names) if names else "还没有自己写的插件。")
