"""token 账本插件：把每次模型调用的真实用量记下来，按天/按用途看。

为什么单独一个插件：账本要覆盖「所有插件的主回复」，挂在 on_llm_response 上最省事；
真正的存储与查询逻辑在 `qq/scripts/ledger.py`（memory / proactive 也 import 它，
这样辅助调用（心情判断、提炼、梦、主动搭话）能记到同一个库里）。

命令：
    /账单              今日分用途 + 最近 7 天
    /账单 预算 300000  设日预算（0 = 不限；超了非必要调用会自动停）
"""
from __future__ import annotations

import sys
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
try:
    import ledger  # noqa: E402
except Exception as _exc:  # noqa: BLE001
    ledger = None
    logger.warning(f"[ledger] 账本模块不可用: {_exc}")

DEFAULT_DAILY_BUDGET = 0     # 0 = 不限


class Ledger(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}
        if ledger is None:
            return
        try:
            budget = int(self.config.get("daily_budget", DEFAULT_DAILY_BUDGET) or 0)
        except (TypeError, ValueError):
            budget = 0
        ledger.set_state(daily_budget=max(0, budget))
        logger.info(f"[ledger] 账本已就绪：{ledger.DB_PATH}（日预算 "
                    f"{ledger.daily_budget() or '不限'}）")

    @filter.on_llm_response()
    async def record_reply(self, event: AstrMessageEvent, resp) -> None:
        """主回复记账。kind 由调用方用 event.set_extra("dafeiyu_llm_kind") 指定。"""
        if ledger is None:
            return
        try:
            kind = str(event.get_extra("dafeiyu_llm_kind") or "reply")
            ledger.record_usage(kind, resp)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[ledger] 主回复记账失败: {exc!r}")

    @filter.command("账单")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def show_bill(self, event: AstrMessageEvent):
        """看今天的分用途用量和最近 7 天曲线（/账单 预算 300000 可设日预算）"""
        if ledger is None:
            yield event.plain_result("账本模块没加载。")
            return
        arg = (event.message_str or "").strip()
        if "预算" in arg:
            num = "".join(ch for ch in arg.split("预算", 1)[1] if ch.isdigit())
            if not num:
                yield event.plain_result(
                    f"现在日预算：{ledger.daily_budget() or '不限'}。用法：/账单 预算 300000（0 = 不限）")
                return
            value = int(num)
            ledger.set_state(daily_budget=value)
            self.config["daily_budget"] = value
            yield event.plain_result(
                f"日预算已设为 {value or '不限'}" + ("，明天按新预算算。" if value else "。"))
            return
        yield event.plain_result(ledger.summary_text(7))
