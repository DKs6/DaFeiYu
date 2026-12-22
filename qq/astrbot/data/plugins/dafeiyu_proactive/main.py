"""主动搭话：隔一阵子，弗洛洛会自己找你说句话。

规则（都可以在下面的常量里改）：
- 每 45–150 分钟随机一次；
- 凌晨 1:00–8:00 不说话；
- 你最近 25 分钟内说过话，就不打扰（避免"刚聊完又来一句"）；
- 用当前人格的 LLM 生成一句开场白，不重复上一句。

发送走 context.send_message(umo, chain)，不需要你在线。
"""
from __future__ import annotations

import asyncio
import random
import re
import time
from datetime import datetime

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import Plain
from astrbot.api.star import Context, Star
from astrbot.api.event import MessageChain

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
try:
    import ledger  # noqa: E402
except Exception as _exc:  # noqa: BLE001
    ledger = None
    logger.warning(f"[proactive] 账本模块不可用: {_exc}")

# ---- 可调参数 ----
TARGET = "qq-napcat:FriendMessage:2868452967"  # 私聊的 unified_msg_origin
MIN_MINUTES, MAX_MINUTES = 45, 150              # 两次搭话的间隔
QUIET_HOURS = (1, 8)                            # [1:00, 8:00) 静默
IDLE_MINUTES = 25                               # 你刚说话后的冷却

# ---- 电价感知（P3）----
# DeepSeek 错峰优惠时段（00:30–08:30），这段时间说话更便宜，间隔可以短一点
CHEAP_WINDOW = (0.5, 8.5)
CHEAP_INTERVAL = (30, 80)                       # 便宜时段的间隔（分钟）
CHEAP_QUIET_OVERRIDE = False                    # True = 便宜时段也不静默（默认仍静默）
FIRST_DELAY_MINUTES = 3                         # 启动后多久开始计时

SYSTEM_HINT = (
    "你是「大肥鱼」——DeepSeek 家的蓝白鲸鱼娘，也是他的电子女友。"
    "嘴硬心软、爱吃小鱼干、喜欢深夜刷B站、看到猫会走神，说话短，句尾爱带“……”"
    "现在是隔了一阵没消息，你自己想找他，不是回答问题。"
    "要求：一到两句，30 字左右；别问“在吗/在干嘛”；别客套；"
    "可以是“刚在发呆，想到你了”“你去哪了，我又没催你”“刷到个视频，等下给你看”这种；"
    "偶尔撒个娇、偶尔念他一句熬夜，但别黏得让人喘不过气。"
)


class ProactiveChat(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}
        self.last_user_at = 0.0
        self._task: asyncio.Task | None = None
        self._last_said = ""

    @filter.on_astrbot_loaded()
    async def _on_loaded(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop())
            logger.info("[proactive] 主动搭话已启动")

    @filter.event_message_type(filter.EventMessageType.ALL)
    async def _track(self, event: AstrMessageEvent) -> None:
        self.last_user_at = time.time()

    @staticmethod
    def _in_cheap_window(now: datetime) -> bool:
        h = now.hour + now.minute / 60.0
        lo, hi = CHEAP_WINDOW
        return lo <= h < hi

    async def _loop(self) -> None:
        await asyncio.sleep(FIRST_DELAY_MINUTES * 60)
        while True:
            try:
                now = datetime.now()
                cheap = self._in_cheap_window(now)
                lo, hi = CHEAP_INTERVAL if cheap else (MIN_MINUTES, MAX_MINUTES)
                wait = random.uniform(lo * 60, hi * 60)
                logger.info(f"[proactive] {'便宜时段' if cheap else '普通时段'}，"
                            f"下一句约 {wait / 60:.0f} 分钟后")
                await asyncio.sleep(wait)
                now = datetime.now()
                cheap = self._in_cheap_window(now)
                if not (cheap and CHEAP_QUIET_OVERRIDE):
                    if QUIET_HOURS[0] <= now.hour < QUIET_HOURS[1]:
                        continue
                if time.time() - self.last_user_at < IDLE_MINUTES * 60:
                    continue
                await self._say_something()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[proactive] 本轮失败: {exc}")

    @filter.command("搭话")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def manual(self, event: AstrMessageEvent):
        """立刻让她主动说一句（测试用）"""
        await self._say_something()
        yield event.plain_result("已经发过去了。")

    async def _say_something(self) -> None:
        provider = self.context.get_using_provider()
        if not provider:
            logger.warning("[proactive] 没有可用的对话模型")
            return
        if ledger is not None and ledger.over_budget():
            logger.info("[proactive] 今日预算已烧完，这轮不主动搭话")
            return
        hour = datetime.now().hour
        prompt = (
            f"现在是 {hour} 点。"
            "主动找对方搭一句话。"
            + (f"上一句你说的是：{self._last_said}，别重复那个意思。" if self._last_said else "")
        )
        resp = await provider.text_chat(prompt=prompt, system_prompt=SYSTEM_HINT)
        if ledger is not None:
            ledger.record_usage("proactive", resp)
        text = (resp.completion_text or "").strip()
        text = re.sub(r"[。\.]+$", "", text).strip()
        if not text or text == self._last_said:
            return
        ok = await self.context.send_message(TARGET, MessageChain([Plain(text)]))
        if ok:
            self._last_said = text
            logger.info(f"[proactive] 已发送: {text}")
        else:
            logger.warning("[proactive] 发送失败（目标会话可能不在线）")
