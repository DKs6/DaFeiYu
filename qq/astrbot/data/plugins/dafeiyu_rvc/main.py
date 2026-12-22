"""大肥鱼 · 换声（RVC）

把一段干声（语音 / 清唱 / 歌曲人声）换成弗洛洛的音色。
本插件只做「调度」：真正的推理在 qq/rvc 的独立环境里跑，避免污染 AstrBot。

命令：
  /换声          ← 回复一条语音或音频文件
  /换声 3        ← 顺便升 3 个半音（唱女声常用）
  /换声状态      ← 看模型在不在、服务能不能用
"""
from __future__ import annotations

import asyncio
import subprocess
import sys
import time
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import File, Record
from astrbot.api.star import Context, Star

QQ_ROOT = Path(__file__).resolve().parents[4]      # DaFeiYu/qq
RVC_ROOT = QQ_ROOT / "rvc"
RVC_PY = RVC_ROOT / ".venv310" / "Scripts" / "python.exe"
CONVERT = QQ_ROOT / "scripts" / "rvc_convert.py"
MODEL = RVC_ROOT / "repo" / "assets" / "weights" / "fururu32.pth"
WORK = QQ_ROOT / "rvc" / "tmp"


class RvcVoice(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}
        WORK.mkdir(parents=True, exist_ok=True)

    # ---------- 工具 ----------
    @staticmethod
    def _find_media(event: AstrMessageEvent):
        """从本条消息或被引用的消息里找语音/音频。"""
        chains = []
        try:
            chains.append(getattr(event.message_obj, "message", None) or [])
        except Exception:  # noqa: BLE001
            pass
        try:
            quoted = event.get_messages()
            if quoted:
                chains.append(quoted)
        except Exception:  # noqa: BLE001
            pass
        for chain in chains:
            for comp in chain or []:
                if isinstance(comp, (Record, File)):
                    return comp
        return None

    @staticmethod
    def _local_path(comp) -> str:
        if isinstance(comp, Record):
            return comp.convert_to_file_path()
        path = comp.get_file() if hasattr(comp, "get_file") else ""
        return path or ""

    def _convert(self, src: Path, dst: Path, pitch: int) -> tuple[bool, str]:
        if not MODEL.exists():
            return False, "模型还没训好（fururu32.pth 不存在）"
        env = dict(__import__("os").environ)
        env["PYTHONPATH"] = str(RVC_ROOT / "repo")
        env["PATH"] = str(QQ_ROOT / "bin") + ";" + env.get("PATH", "")
        cmd = [str(RVC_PY), str(CONVERT), str(src), str(dst), "--pitch", str(pitch)]
        proc = subprocess.run(cmd, cwd=str(RVC_ROOT), env=env, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=600)
        tail = "\n".join((proc.stdout or proc.stderr or "").strip().splitlines()[-4:])
        return (proc.returncode == 0 and dst.exists()), tail

    # ---------- 命令 ----------
    @filter.command("换声")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def convert_voice(self, event: AstrMessageEvent):
        """回复一条语音/音频，把它换成弗洛洛的音色（可加音高，如 /换声 3）"""
        arg = (event.message_str or "").replace("/换声", "").strip()
        if "状态" in arg:
            yield event.plain_result(self._status())
            return
        pitch = 0
        for token in arg.split():
            if token.lstrip("+-").isdigit():
                pitch = int(token)
                break
        comp = self._find_media(event)
        if comp is None:
            yield event.plain_result("要回复一条语音或音频文件再发 /换声，比如：\n/换声\n/换声 3")
            return
        try:
            src = Path(self._local_path(comp))
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[rvc] 取音频失败: {exc}")
            yield event.plain_result("这个音频我拿不到，换一条试试。")
            return
        if not src.exists():
            yield event.plain_result("音频文件没下载下来，稍后再试。")
            return
        stamp = time.strftime("%Y%m%d-%H%M%S")
        dst = WORK / f"{stamp}-{pitch:+d}.wav"
        yield event.plain_result("在换声了，等一下…")
        ok, info = await asyncio.to_thread(self._convert, src, dst, pitch)
        if not ok:
            logger.error(f"[rvc] 换声失败: {info}")
            yield event.plain_result(f"没换成：{info[:120]}")
            return
        logger.info(f"[rvc] 换声完成 {src.name} → {dst.name}（音高 {pitch:+d}）")
        yield event.chain_result([Record(file=str(dst), url=str(dst), text="换好了")])

    @filter.command("换声状态")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def rvc_status(self, event: AstrMessageEvent):
        """看换声模型在不在"""
        yield event.plain_result(self._status())

    def _status(self) -> str:
        if not RVC_PY.exists():
            return "换声环境没装好（qq/rvc/.venv310 不存在）"
        if not MODEL.exists():
            return "训练还没完成：fururu32.pth 还没生成"
        mb = MODEL.stat().st_size / 2**20
        return f"换声可用：fururu32.pth（{mb:.0f}MB），音高默认 0"
