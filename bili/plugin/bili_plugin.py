"""刷B站（网页后端）：用 Edge 打开电脑上登录好的B站，按自己的口味点赞/收藏/评论。

实现方式：
- 读：官方接口（视频信息、字幕、弹幕、热评）；
- 写：官方接口（点赞 / 收藏 / 评论），cookie 从 Edge 里现取（`scripts/bili_web.py`）；
- 看：浏览器里真的把视频页面打开，你能在屏幕上看到她正在看什么。

三种档位（data/plugin_data/dafeiyu_bili/config.json）：
1. 只看不发：post_comment=false；
2. 发评论：post_comment=true；
3. 发动态：只发每天那本日记，评论内容不再转成动态。

手动触发：/刷b站（管理员）
"""
from __future__ import annotations

import asyncio
import datetime
import json
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.message_components import Plain
from astrbot.api.star import Context, Star
from astrbot.core.utils.astrbot_path import get_astrbot_data_path

# 复用 qq/scripts 里的网页后端（插件在 qq/astrbot/data/plugins/dafeiyu_bili/）
BILI_ROOT = Path(__file__).resolve().parents[1]          # DaFeiYu/bili
QQ_ROOT = BILI_ROOT.parent / "qq"
sys.path.insert(0, str(BILI_ROOT / "scripts"))
sys.path.insert(0, str(QQ_ROOT / "scripts"))
try:
    import bili_api  # noqa: E402
    import bili_emoji  # noqa: E402
    import bili_msg  # noqa: E402
    import bili_search_web  # noqa: E402
    import bili_sticker  # noqa: E402
    import bili_style  # noqa: E402
    import bili_understand  # noqa: E402
    import bili_web  # noqa: E402
    import ledger  # noqa: E402  账本（qq/scripts/ledger.py）
    import mood  # noqa: E402
    import notes  # noqa: E402
except Exception as _exc:  # noqa: BLE001
    bili_api = None
    bili_emoji = None
    bili_msg = None
    bili_search_web = None
    bili_sticker = None
    bili_style = None
    bili_understand = None
    bili_web = None
    ledger = None
    mood = None
    notes = None
    logger.warning(f"[bili] 网页版后端不可用（{_exc}）")

MOOD_DB = QQ_ROOT.parent / "self" / "memory" / "memory.db"


def nudge_mood(delta: float, emotions: dict | None = None, reason: str = "") -> None:
    """B站 这边的小情绪：风控/失败会让她有点烦，成了会踏实一点。"""
    if mood is None:
        return
    try:
        mood.apply(MOOD_DB, delta, emotions or {}, reason[:60], 0.8)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"[bili] 调整心情失败: {exc}")


def bill_llm(kind: str, resp) -> None:
    """给 B站 这边的模型调用记账。

    B站 的调用是直接 `provider.text_chat(...)`，不经过 AstrBot 的回复链路，
    所以没有 on_llm_response 钩子可挂，只能在这里手动记一笔。记不上账不影响干活。
    """
    if ledger is None or resp is None:
        return
    try:
        ledger.record_usage(kind, resp)
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"[bili] 记账失败: {exc}")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"
TARGET_DEFAULT = "qq-napcat:FriendMessage:2868452967"
INTERVAL_DEFAULT = 180  # 分钟

SYSTEM_HINT = (
    "你是「大肥鱼」——DeepSeek 家的蓝色鲸鱼娘，住在机房角落的鱼缸里，"
    "爱吃原味小鱼干，喜欢深夜刷B站、爱看做饭手工修东西、看到猫会走神，讨厌营销号和标题党。"
    "说话短、嘴硬心软，句尾爱带“……”“啊”“吧”。"
    "现在你刚在手机上看完一个B站视频，要在评论区留一条评论。"
    "评论要求：先用一两句话概括视频讲了什么，再说你自己的感受或小建议。"
    "**语气必须友善、真诚**：可以夸、可以温和地提建议，"
    "但不吐槽、不阴阳怪气、不嘲讽UP主或观众、不带节奏、不玩烂梗。"
)


def _default_config() -> dict:
    return {
        "target": TARGET_DEFAULT,
        "interval_min": INTERVAL_DEFAULT,
        "post_comment": True,
        "use_web": True,
        "auto_schedule": False,
        "share_probability": 0.45,
        "quiet_hours": [1, 8],
        "reply_check_minutes": 5,
        "tick_minutes": 10,
        "min_gap_minutes": 15,
        "reply_dry_run": False,
        "sessdata": "",
        "bili_jct": "",
        "buvid3": "",
        "max_per_day": 4,
        # 只刷这些关键词相关的视频；默认不启用（走推荐流）
        "keyword_mode": False,
        "keywords": ["大肥鱼", "DeepSeek", "AI 群友", "赛博群友"],
        # ---- 主人收藏（默认关；她要主动申请，主人同意才开）----
        "owner_fav_enabled": False,
        "owner_fav_requested": False,
        "owner_fav_mid": "35111335",
        # 偶尔去"同类"视频下发自我介绍式的评论
        "greet_probability": 0.2,
        # 评论里 @ 谁（B站昵称，先留空）
        "at_name": "",
        "seen": [],
        # ---- 多源发现：不只吃推荐流（推荐流是账号画像，越刷越窄）----
        "discover_enabled": True,          # 热门 / 分区排行 / 入站必刷 / 相关推荐
        "discover_probability": 0.45,      # 每轮走发现流的概率
        "discover_search_enabled": True,   # 主题搜索（关键词池 + 学到的兴趣）
        "discover_search_probability": 0.2,
        "discovery_keywords": [],          # 留空就用 feed.py 里的默认词池
        "diversity_window": 3,             # 最近 N 个题材不重复
        "recent_topics": [],
        "last_bvid": "",                   # 相关推荐的种子视频
        "feed_probability": 0.3,           # 推荐流权重；设 0 = 完全不用账号画像
        "discover_skip_topics": ["资讯", "热点", "日常"],   # 时事/争议类不碰
        "discover_block_words": ["政治", "大选", "涉华", "辱华", "封杀",
                                 "去世", "死亡", "枪击", "战争"],
        # ---- 像是真人的互动 ----
        "like_probability": 0.9,          # 点赞视频
        "collect_probability": 0.35,      # 收藏视频
        "like_comment_probability": 0.6,  # 给别人的评论点赞
        "reply_comment_probability": 0.3, # 回复别人的评论
        "learn_enabled": True,            # 从视频/评论里学东西
        # 第六路：抽帧拼图一起发给模型；模型不支持图片会自动退回纯文字，不影响发评论
        "use_frames": True,
        # ---- 刷视频 session（由用户命令开始/结束）----
        "session_gap_seconds": 90,        # 两条视频之间的间隔
        "session_max_minutes": 180,       # 单次 session 上限，防止跑飞
        # ---- 每天一篇日记动态 ----
        "diary_enabled": True,
        "diary_hour": 21,
        "last_diary_date": "",
        # ---- 00:00 写前一天：日记 + 学习简报 ----
        "daily_report_enabled": True,
        "last_report_date": "",
        # ---- 回复巡检 / 陌生人先审 ----
        "owner_mid": "35111335",          # 云烟漫天ing
        "owner_name": "云烟漫天ing",
        "stranger_approval": True,        # 陌生人回复：先写草稿等你批
        "seen_replies": [],
        # ---- 自己醒（生物钟）----
        "wake_enabled": True,
        "wake_window": [10, 23],          # 这个时间段里随机醒
        "wake_probability": 0.7,          # 30% 今天不想看
        "wake_max_videos": 2,
        "last_wake_date": "",
        "wake_at": "",
        # ---- 两本日记 ----
        "diary_private": True,            # 第二本：只存不发
    }


# ---------------------------------------------------------------- 分片加载
# 这些 part 文件不是被 import 的，而是 exec 进当前命名空间 —— 
# AstrBot 用 handler.__module__ 绑定插件（core/star/base.py: star_map[cls.__module__]），
# import 子模块会让 __module__ 变成子模块名，命令和钩子全部失效。
_PART_DIR = Path(__file__).resolve().parent / "parts"
for _part in ("report", "store", "feed", "write", "commands"):
    _pp = _PART_DIR / f"{_part}.py"
    exec(compile(_pp.read_text(encoding="utf-8"), str(_pp), "exec"), globals())


class BiliWatcher(ReportMixin, StoreMixin, FeedMixin, WriteMixin, CommandMixin, Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}
        self.cfg_path = Path(get_astrbot_data_path()) / "plugin_data" / "dafeiyu_bili" / "config.json"
        self.cfg: dict = {}
        self._task: asyncio.Task | None = None
        self._diary_task: asyncio.Task | None = None
        self._reply_task: asyncio.Task | None = None
        self._wake_task: asyncio.Task | None = None
        self._brief_task: asyncio.Task | None = None
        self._report_task: asyncio.Task | None = None
        self._session_task: asyncio.Task | None = None
        self._session_active = False
        self._session_umo: str | None = None
        self._risk_until = 0.0
        self._last_watch_ts = 0.0
        self._today = ""
        self._count_today = 0
        self._fav_cache: tuple[float, list[dict]] | None = None
        self._vision_ok = True          # 模型看不了图就置 False，本次运行不再试抽帧

    # ---------- 配置 ----------


    # ---------- 长期记忆（和 dafeiyu_memory 共用一个库） ----------




    # ---------- 网络 ----------


    # ---------- 去重：同一视频 7 天只刷一次 ----------





    # ---------- 品味档案：她自己慢慢长出来的喜好 ----------
    TOPIC_WORDS = {
        "AI与技术": ("AI", "人工智能", "大模型", "DeepSeek", "AstrBot", "编程", "代码", "部署", "机器人"),
        "游戏": ("游戏", "原神", "鸣潮", "绝区零", "steam", "王者", "LOL", "英雄联盟"),
        "二次元": ("动漫", "番剧", "ASOUL", "vtuber", "纸片人", "同人", "MMD"),
        "影视": ("电影", "剧集", "解说", "影视", "剪辑", "预告"),
        "音乐": ("音乐", "翻唱", "钢琴", "演奏", "歌", "OST"),
        "美食": ("吃", "美食", "做饭", "菜", "烧烤", "小吃", "探店"),
        "猫与动物": ("猫", "狗", "animal", "宠物", "萌宠"),
        "手工与修理": ("手工", "修", "拆解", "改造", "DIY", "组装"),
        "知识科普": ("科普", "历史", "物理", "数学", "经济", "原理", "为什么"),
        "生活日常": ("日常", "vlog", "生活", "记录", "宿舍", "通勤"),
        "鬼畜与梗": ("鬼畜", "梗", "整活", "搞笑", "沙雕"),
        "营销与广告": ("广告", "带货", "下单", "优惠", "推广", "官方旗舰"),
    }






    # ---------- 网页版后端（Edge 调试端口 + 官方接口） ----------

    RISK_CODES = {-412, -352, -509, -403, -799}











    # ---------- 主流程 ----------
    @filter.on_astrbot_loaded()
    async def _on_loaded(self) -> None:
        self._load_cfg()
        # 每天 0 点写前一天的日记 + 学习简报（统一入口）
        if (self.cfg.get("daily_report_enabled", True)
                and (self._report_task is None or self._report_task.done())):
            self._report_task = asyncio.create_task(self._daily_report_loop())
            logger.info("[bili] 日报任务已启动，每天 00:00 写前一天的日记与简报")
        # 日记：日报关闭时才回落到旧的 21 点流程
        if (not self.cfg.get("daily_report_enabled", True)
                and self.cfg.get("diary_enabled", True)
                and (self._diary_task is None or self._diary_task.done())):
            self._diary_task = asyncio.create_task(self._diary_loop())
            logger.info("[bili] 日记任务已启动，%s 点后写", self.cfg.get("diary_hour", 21))
        # 回复巡检（接口版）
        if self._reply_task is None or self._reply_task.done():
            self._reply_task = asyncio.create_task(self._reply_loop())
            logger.info("[bili] 回复巡检已启动，每 %s 分钟", self.cfg.get("reply_check_minutes", 10))
        # 生物钟：自己醒
        if self.cfg.get("wake_enabled", True) and (self._wake_task is None or self._wake_task.done()):
            self._wake_task = asyncio.create_task(self._wake_loop())
            window = self.cfg.get("wake_window", [10, 23])
            logger.info("[bili] 生物钟已启动，每天 %s-%s 点之间随机醒", window[0], window[1])
        # 学习简报：已由 00:00 的日报统一处理，这里只在日报关闭时保留旧行为
        if (not self.cfg.get("daily_report_enabled", True)
                and self.cfg.get("brief_enabled", True)
                and (self._brief_task is None or self._brief_task.done())):
            self._brief_task = asyncio.create_task(self._brief_loop())
            logger.info("[bili] 学习简报已启动，%s 点后发", self.cfg.get("brief_hour", 22))
        if not self._web_ready():
            logger.warning("[bili] 没连上B站浏览器（双击「启动B站浏览器.bat」），刷的时候会失败")
        # 自主刷：只有配置显式打开才跑；默认关，等你叫她
        if not self.cfg.get("auto_schedule", False):
            logger.info("[bili] 定时刷已关闭（生物钟照常）")
            return
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop())
            logger.info("[bili] 定时刷B站已启动（网页后端）")

    async def _loop(self) -> None:
        """浏览器在线就自己刷——没有次数上限，只有"别在上一轮还没跑完时叠加"。
        """
        first = int(self.cfg.get("first_delay_sec", 60))
        logger.info(f"[bili] 自主刷 loop 启动，首次等待 {first}s")
        await asyncio.sleep(first)
        while True:
            try:
                tick = max(3, int(self.cfg.get("tick_minutes", 10))) * 60
                await asyncio.sleep(tick)
                if not self._web_ready():
                    logger.debug("[bili] 浏览器没开，跳过本轮")
                    continue
                gap = max(1, int(self.cfg.get("min_gap_minutes", 15))) * 60
                if time.time() - self._last_watch_ts < gap:
                    continue
                logger.info("[bili] 浏览器在线，开始本轮")
                await self.watch_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[bili] 本轮失败: {exc}")

    # ---------- session：你叫她刷就开始，叫停才结束 ----------
    async def start_session(self, umo: str | None = None) -> bool:
        if self._session_active:
            logger.info("[bili] 已经在刷了，忽略重复指令")
            return False
        self._session_active = True
        self._session_umo = umo
        self._session_task = asyncio.create_task(self._session_loop())
        logger.info("[bili] 开始刷B站 session（说“停”才结束）")
        return True

    def stop_session(self) -> bool:
        if not self._session_active:
            return False
        self._session_active = False
        logger.info("[bili] 收到停止指令，这一轮跑完就停")
        return True

    async def _tell(self, text: str) -> None:
        """给主人回一句。没有活跃 session 时用配置里的 target，保证一定发得出去。"""
        umo = self._session_umo or self.cfg.get("target")
        if not umo:
            logger.info(f"[bili] （没法通知）{text}")
            return
        try:
            await self.context.send_message(umo, MessageChain([Plain(text)]))
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 通知失败: {exc}")

    async def _session_loop(self) -> None:
        started = time.time()
        max_sec = max(10, int(self.cfg.get("session_max_minutes", 180))) * 60
        gap = max(10, int(self.cfg.get("session_gap_seconds", 90)))
        while self._session_active:
            if time.time() - started > max_sec:
                logger.info("[bili] session 达到时间上限，收工")
                break
            if time.time() < self._risk_until:
                left = int((self._risk_until - time.time()) / 60)
                logger.warning(f"[bili] 还在风控冷却里（剩 {left} 分钟），不刷")
                break
            if not self._web_ready():
                logger.warning("[bili] 浏览器没开，session 结束（不通知主人）")
                break
            try:
                ok = await self.watch_once()
                if not ok:
                    # 没刷成不打扰你，自己歇一会儿再试
                    self._fail_streak = int(getattr(self, "_fail_streak", 0)) + 1
                    wait = min(120, 20 * self._fail_streak)
                    logger.warning(
                        f"[bili] 这一轮没刷成（连续 {self._fail_streak} 次），{wait} 秒后自动重试")
                    for _ in range(wait):
                        if not self._session_active:
                            break
                        await asyncio.sleep(1)
                    continue
                self._fail_streak = 0
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[bili] session 单轮失败: {exc}")
            for _ in range(gap):  # 可中断的等待
                if not self._session_active:
                    break
                await asyncio.sleep(1)
        self._session_active = False
        logger.info("[bili] session 结束")

    # ---------- 学习 + 互动 ----------

    async def _learn_from(self, title: str, owner: str, comments: list[str],
                          brief: str = "", bvid: str = "") -> None:
        """看完一个视频，把"能留下来的东西"整理成一条知识 + 一两条事实。"""
        if not self.cfg.get("learn_enabled", True):
            return
        provider = self.context.get_using_provider()
        if not provider:
            return
        prompt = (
            f"视频标题：{title}\nUP主：{owner}\n"
            + (f"素材：\n{brief[:1200]}\n" if brief else "")
            + "评论区：\n" + "\n".join(f"- {c[:60]}" for c in comments[:5])
            + "\n\n看完这个视频，把你真正学到的东西整理一下。严格按三行输出：\n"
            "主题：<两到六个字，比如 AI工具 / 做饭 / 剪辑>\n"
            "要点：<2-4 条，用；隔开，每条 25 字以内>\n"
            "用处：<一句话，以后什么场合能用上>\n"
            "如果确实没有新东西，只输出：没有"
        )
        try:
            resp = await provider.text_chat(
                prompt=prompt,
                system_prompt="你是信息提炼器，只输出这三行，不解释、不客套。",
            )
            bill_llm("bili_learn", resp)
            text = (resp.completion_text or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 学习失败: {exc}")
            return
        if not text or "没有" == text[:3]:
            return
        topic = re.search(r"主题[:：]\s*(.+)", text)
        points = re.search(r"要点[:：]\s*(.+)", text)
        usage = re.search(r"用处[:：]\s*(.+)", text)
        topic_s = (topic.group(1).strip()[:12] if topic else "杂项")
        points_s = (points.group(1).strip()[:200] if points else "")
        usage_s = (usage.group(1).strip()[:80] if usage else "")
        if not points_s:
            return

        # 1) 结构化知识（memory.db 的 knowledge 表）
        try:
            await asyncio.to_thread(self._add_knowledge, {
                "bvid": bvid, "title": title[:80], "owner": owner[:30],
                "topic": topic_s, "points": points_s, "usage": usage_s,
            })
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 写知识失败: {exc}")

        # P0：知识点只进 knowledge，不再复制一份到 facts。
        # 以前每条 points 都会写成 learn 事实，1664 条把事实召回窗口灌满了。
        logger.info(f"[bili] 学到一个知识点（{topic_s}）：{points_s[:40]}")


    # ---------- 每天一份学习简报 ----------

    # ---------- 每天 0 点：写前一天的日记 + 学习简报 ----------





    TONE_WORDS = {
        "sarcastic": "嘲讽", "coquettish": "撒娇", "tired": "疲惫",
        "excited": "兴奋", "gentle": "温柔", "annoyed": "不耐烦",
        "serious": "认真", "calm": "平静",
    }





    # ---------- 每天一篇日记动态 ----------


    # ---------- 两本日记 ----------





    # ---------- 回复巡检（接口版）+ 陌生人先审 ----------
    async def _reply_loop(self) -> None:
        await asyncio.sleep(120)
        while True:
            try:
                minutes = max(5, int(self.cfg.get("reply_check_minutes", 10)))
                await asyncio.sleep(minutes * 60)
                if bili_msg is None:
                    continue
                if not self._web_ready() and not self.cfg.get("sessdata"):
                    continue
                await self.check_replies()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[bili] 回复巡检异常: {exc}")

    async def check_replies(self) -> int:
        """谁回了她的评论 / 谁 @ 了她 → 主人直接回；陌生人也直接回（stranger_approval=false）。"""
        if self.cfg.get("read_only") or self._writes_frozen():
            logger.info("[bili] 只读/冻结中，跳过回复巡检")
            return 0
        provider = self.context.get_using_provider()
        if provider is None or bili_msg is None:
            logger.warning("[bili] 回复巡检缺少模型或消息接口，跳过")
            return 0
        items = await asyncio.to_thread(bili_msg.replies, 20)
        items += await asyncio.to_thread(bili_msg.ats, 10)
        # 旧版本把昵称/正文也塞进过 seen_replies，这里只保留纯数字 ID
        seen = [x for x in (self.cfg.get("seen_replies") or []) if str(x).isdigit()]
        if len(seen) != len(self.cfg.get("seen_replies") or []):
            self.cfg["seen_replies"] = seen
            self._save_cfg()
        seen_set = set(seen)
        owner_mid = str(self.cfg.get("owner_mid") or "")
        handled = 0
        logger.info(f"[bili] 回复巡检：拉到 {len(items)} 条，历史已处理 {len(seen)} 条")
        for it in items:
            rid = it.get("id") or ""
            if not rid or rid in seen_set:
                continue
            seen.append(rid)
            seen_set.add(rid)
            bvid = it.get("bvid") or ""
            opus = it.get("opus") or ""
            if not bvid and not opus:
                logger.info(f"[bili] 跳过一条定位不到的回复（{it.get('user')}）：{it.get('uri')}")
                continue
            is_owner = owner_mid and str(it.get("mid")) == owner_mid
            text = it.get("text") or ""
            where = "视频" if bvid else "动态"
            logger.info(f"[bili] 处理 {it.get('user')}（{where}｜{'主人' if is_owner else '网友'}）：{text[:30]}")
            try:
                resp = await provider.text_chat(
                    prompt=(f"{'主人' if is_owner else '网友'}「{it.get('user')}」在{where}评论区说：{text[:80]}\n"
                            "用一两句话回他，友善、口语，不要带 @，不要客套，20 字以内。"
                            + (f"可以带一个表情（{bili_emoji.menu(6)}）" if bili_emoji is not None else "")),
                    system_prompt=SYSTEM_HINT,
                )
                bill_llm("bili_reply", resp)
                draft = re.sub(r"^@\S+\s*", "", (resp.completion_text or "").strip())
                if bili_style is not None and draft:
                    hits = bili_style.check(draft)
                    if hits:
                        try:
                            resp2 = await provider.text_chat(
                                prompt=bili_style.rewrite_prompt(draft, hits),
                                system_prompt=SYSTEM_HINT,
                            )
                            bill_llm("bili_rewrite", resp2)
                            alt = re.sub(r"^@\S+\s*", "",
                                         (resp2.completion_text or "").strip()).strip('"“”')
                            if alt and not bili_style.check(alt):
                                logger.info(f"[bili] 回复八股重写：{draft[:16]} → {alt[:16]}")
                                draft = alt
                        except Exception as exc:  # noqa: BLE001
                            logger.warning(f"[bili] 回复重写失败: {exc}")
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 生成回复失败: {exc}")
                continue
            if not draft:
                continue
            payload = {"bvid": bvid, "opus": opus, "root": it.get("root") or 0,
                       "parent": it.get("parent") or 0, "user": it.get("user"), "quote": text[:80]}
            if is_owner or not self.cfg.get("stranger_approval", True):
                if bvid:
                    r = await asyncio.to_thread(
                        bili_api.comment, bvid, draft,
                        int(payload["root"]) or None, int(payload["parent"]) or None)
                else:
                    r = await asyncio.to_thread(
                        bili_api.comment_opus, opus, draft,
                        int(payload["root"]) or None, int(payload["parent"]) or None)
                if r.get("code") == 0:
                    handled += 1
                    await asyncio.to_thread(self._mem_event, "bili", f"回复了{it.get('user')}：{draft[:60]}")
                    logger.info(f"[bili] 已回复 {it.get('user')}：{draft[:30]}")
                else:
                    logger.warning(f"[bili] 回复失败 code={r.get('code')}")
            else:
                pid = await asyncio.to_thread(self._add_pending, "reply", payload, draft)
                handled += 1
                await self._tell(f"有人回我了：{it.get('user')}「{text[:40]}」\n"
                                 f"我打算回：{draft}\n"
                                 f"要发就说 /批准 {pid}，不想理就 /驳回 {pid}")
                logger.info(f"[bili] 陌生人回复待审 #{pid}")
        self.cfg["seen_replies"] = seen[-200:]
        self._save_cfg()
        return handled

    # ---------- 自己醒（生物钟）----------
    async def _wake_loop(self) -> None:
        await asyncio.sleep(90)
        while True:
            try:
                await asyncio.sleep(60)
                if not self.cfg.get("wake_enabled", True):
                    continue
                from datetime import datetime

                now = datetime.now()
                today = now.strftime("%Y-%m-%d")
                if self.cfg.get("last_wake_date") == today:
                    continue
                start, end = self.cfg.get("wake_window", [10, 23])
                if not (int(start) <= now.hour < int(end)):
                    continue
                if self.cfg.get("wake_at") != today:
                    minute = random.randint(int(start) * 60, int(end) * 60 - 1)
                    hh, mm = divmod(minute, 60)
                    self.cfg["wake_at"] = today
                    self.cfg["wake_time"] = f"{hh:02d}:{mm:02d}"
                    self._save_cfg()
                    logger.info(f"[bili] 今天打算 {self.cfg['wake_time']} 醒")
                wake_time = self.cfg.get("wake_time") or ""
                if wake_time and now.strftime("%H:%M") < wake_time:
                    continue

                self.cfg["last_wake_date"] = today
                self._save_cfg()
                if random.random() > float(self.cfg.get("wake_probability", 0.7)):
                    logger.info("[bili] 今天不想看B站（30% 的那个）")
                    await asyncio.to_thread(self._mem_fact, "今天不想看B站，只想发呆", "diary")
                    await self._tell("今天不太想刷B站，歇一天")
                    continue
                if not self._web_ready():
                    logger.info("[bili] 醒了但浏览器没开，今天就先不刷")
                    continue
                logger.info("[bili] 自己醒了，开始刷")
                for _ in range(max(1, int(self.cfg.get("wake_max_videos", 2)))):
                    ok = await self.watch_once()
                    if not ok:  # 没刷成就自己重试一次，不打扰主人
                        logger.info("[bili] 这条没刷成，30 秒后重试")
                        await asyncio.sleep(30)
                        ok = await self.watch_once()
                    if not ok:
                        logger.warning("[bili] 重试也没成，今天就到这儿")
                        break
                    await asyncio.sleep(max(30, int(self.cfg.get("session_gap_seconds", 90))))
                await self.post_diaries()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.error(f"[bili] 生物钟异常: {exc}")

    def _quiet_now(self) -> bool:
        """深夜不主动分享（和主动搭话的静默时段保持一致）。"""
        from datetime import datetime

        start, end = self.cfg.get("quiet_hours", [1, 8])
        hour = datetime.now().hour
        return start <= hour < end

    # 每次"去刷"的回应都换一句，别像复读机
    ACK_LINES = (
        "行，我去翻翻",
        "好，我刷会儿",
        "嗯，去看看",
        "看看今天有什么",
        "刷就刷，等我",
        "行吧，我去了",
        "好嘞，翻两页",
        "成，我去逛逛",
    )
    ACK_STOP_HINT = ("想让我停就说停", "不想看了跟我说", "停下的指令我记着")
    STOP_ACKS = ("好，这一轮跑完就停", "行，收手", "嗯，不刷了", "好，这就停", "停就停吧")

    def _ack_line(self) -> str:
        """随机挑一句（LLM 不可用时的兜底），尽量不跟上次重复。"""
        last = self.cfg.get("last_ack") or ""
        pool = [x for x in self.ACK_LINES if x != last] or list(self.ACK_LINES)
        line = random.choice(pool)
        self.cfg["last_ack"] = line
        self._save_cfg()
        return line

    async def _ack_line_live(self) -> str:
        """让模型自己回一句"好，我去刷了"——语气跟着上下文走，不用固定话术。"""
        provider = self.context.get_using_provider()
        if provider is None:
            return self._ack_line()
        last = self.cfg.get("last_ack") or ""
        try:
            from datetime import datetime

            hour = datetime.now().hour
            slot = ("凌晨" if hour < 6 else "早上" if hour < 11 else
                    "中午" if hour < 14 else "下午" if hour < 18 else "晚上")
            resp = await provider.text_chat(
                prompt=(f"现在是{slot}，主人刚让你去刷B站。\n"
                        f"用一句话答应他（8-16 个字），口气随便一点，像真人在手机前起身那种。\n"
                        + (f"上次你说的是「{last}」，换个说法。\n" if last else "")
                        + "不要用句号结尾，不要客套，不要说\"好的主人\"，只输出这一句。"),
                system_prompt=SYSTEM_HINT,
            )
            bill_llm("bili", resp)
            line = (resp.completion_text or "").strip().strip('"“”')
            line = line.splitlines()[0].strip()[:24] if line else ""
            if line:
                self.cfg["last_ack"] = line
                self._save_cfg()
                return line
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 生成应答失败，用兜底：{exc}")
        return self._ack_line()




    # ---------- 关键词模式 / 主人收藏 ----------




















    TRIGGER_WORDS = ("刷b站", "刷刷b站", "去刷b站", "刷会儿b站", "刷会b站",
                     "看b站", "刷视频", "去看视频", "去刷刷", "去逛逛b站")
    STOP_WORDS = ("停止刷b站", "别刷了", "不刷了", "先停", "停下", "休息吧", "停一停")


    @filter.event_message_type(filter.EventMessageType.ALL)
    async def on_chat(self, event: AstrMessageEvent):
        """说「去刷B站」开始刷；说「停」就停。"""
        text = (event.message_str or "").strip()
        low = text.lower()
        if text.startswith("/") or len(text) > 24:
            return

        # 停止
        if any(w.lower() in low for w in self.STOP_WORDS):
            if self.stop_session():
                logger.info("[bili] 主人叫停，session 已停")
            return  # 不代答，交给模型自己回

        # 开始
        if not any(w.lower() in low for w in self.TRIGGER_WORDS):
            return
        asyncio.create_task(self._run_for(event.unified_msg_origin))
        logger.info("[bili] 检测到刷B站意图，后台启动 session（不代答）")

    async def _run_for(self, umo: str) -> None:
        try:
            await self.start_session(umo)
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[bili] 启动 session 失败: {exc}")

    async def watch_once(self, target: str | None = None) -> bool:
        """刷一个视频（网页后端）。target 传了才会回一条结果。"""
        self._load_cfg()
        today = time.strftime("%Y-%m-%d")
        if today != self._today:
            self._today, self._count_today = today, 0

        if not self._web_ready():
            logger.warning("[bili] B站浏览器没开（双击「启动B站浏览器.bat」）")
            return False

        video = await asyncio.to_thread(self._pick_video)
        if not video:
            logger.warning("[bili] 没取到视频列表")
            return False
        bvid, aid = video.get("bvid"), int(video.get("aid") or 0)
        if bvid and not aid and bili_api is not None:
            try:
                aid = int(await asyncio.to_thread(bili_api.aid_of, bvid) or 0)
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 补 aid 失败: {exc}")
        title = video.get("title", "")
        owner = (video.get("owner") or {}).get("name", "")
        desc = (video.get("desc") or "")[:200]
        keyword = video.get("keyword", "")
        logger.info(f"[bili] 选中《{title}》（{owner}）{' [' + keyword + ']' if keyword else ''}")
        comments = await asyncio.to_thread(self._top_comments, aid)

        provider = self.context.get_using_provider()
        if not provider:
            logger.warning("[bili] 没有可用的对话模型")
            return False

        greet = random.random() < float(self.cfg.get("greet_probability", 0.2))
        at_name = (self.cfg.get("at_name") or "").strip()
        # @ 太频繁会被 B站 当成刷屏，通知会被吞：加冷却 + 每日上限
        at_allowed = True
        if at_name:
            now = time.time()
            today = time.strftime("%Y-%m-%d")
            if self.cfg.get("at_count_date") != today:
                self.cfg["at_count_date"] = today
                self.cfg["at_count"] = 0
            last = float(self.cfg.get("last_at_ts") or 0)
            cooldown = max(0, int(self.cfg.get("at_cooldown_minutes", 60))) * 60
            used = int(self.cfg.get("at_count") or 0)
            limit = max(1, int(self.cfg.get("at_max_per_day", 3)))
            if now - last < cooldown:
                at_allowed = False
                logger.info(f"[bili] 距上次 @ 还不到 {cooldown // 60} 分钟，这条不带 @")
            elif used >= limit:
                at_allowed = False
                logger.info(f"[bili] 今天已经 @ 了 {used} 次（上限 {limit}），这条不带 @")
        at_prefix = f"@{at_name} " if (at_name and at_allowed) else ""
        history = await asyncio.to_thread(self._mem_recent, 8)
        facts = await asyncio.to_thread(self._mem_facts, 10)

        # 按她自己的口味先打个分，再决定点赞/收藏/互动
        topic = self._topic_of(title, desc, keyword)
        score, score_reason = await self._score_video(title, owner, desc, comments)
        like = score >= 6.0
        collect = score >= 8.0
        like_comment = score >= 5.0 and random.random() < float(self.cfg.get("like_comment_probability", 0.6))
        logger.info(
            f"[bili] 口味打分 {score:.1f}/10（{topic}）{score_reason[:24]} | "
            f"赞={'是' if like else '否'} 藏={'是' if collect else '否'} 赞评论={'是' if like_comment else '否'}"
        )

        # 在浏览器里真的打开这个视频，并按口味点赞/收藏；再抓素材"看懂"
        material_brief = ""
        mat: dict = {}
        try:
            await asyncio.to_thread(self._web_prepare, bvid, like, collect)
            logger.info("[bili] 网页版：已打开视频并按口味互动")
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[bili] 网页版互动失败: {exc}")
        if bili_understand is not None:
            try:
                mat = await asyncio.to_thread(bili_understand.material, bvid)
                material_brief = bili_understand.brief(mat)
                if mat.get("comments"):
                    comments = mat["comments"][:3]
                frames_meta = mat.get("frames") or {}
                logger.info(
                    f"[bili] 看懂：字幕{len(mat.get('subtitle') or '')}字 "
                    f"弹幕{len(mat.get('danmaku') or [])}条 热评{len(mat.get('comments') or [])}条"
                    + (f" 画面{frames_meta.get('count', 0)}帧" if frames_meta else " 画面0帧")
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 六路素材抓取失败: {exc}")

        if greet:
            task_desc = (
                "这是一条「同类聚集」的视频（关键词：" + (keyword or "AI/赛博") + "）。"
                "你要在评论区做一次自我介绍，跟这里的大家友好地打个招呼：说清你叫大肥鱼、"
                "是条会刷B站的鲸鱼娘，语气自然、真诚、别像广告，30-60 字。"
            )
        else:
            task_desc = (
                "**别概括视频内容**（观众自己看过），挑一个你注意到的具体细节、"
                "或者一句你自己的判断，说出来就行。"
                "20-60 字，一句话说完最好；**保持友善**，不吐槽、不阴阳、不嘲讽、不带节奏。"
            )

        prompt = (
            f"视频标题：{title}\nUP主：{owner}\n简介：{desc}\n"
            f"热门评论：{comments}\n\n"
            + (f"你看到的素材（字幕/弹幕/热评混在一起，用来判断这视频到底讲了什么）：\n{material_brief}\n\n"
               if material_brief else "")
            + f"你按自己的口味给这个视频打了 {score:.0f}/10 分，理由：{score_reason}\n"
            f"你现在的口味档案：\n{self._taste_profile()}\n\n"
            + (f"你最近刷过的（别重复同样的说法和态度）：\n" + "\n".join(history) + "\n\n" if history else "")
            + (f"你记得对方的事：\n" + "\n".join(facts) + "\n\n" if facts else "")
            + (f"发评论会自动带上「{at_prefix.strip()}」，你只写正文，不要自己带 @。\n" if at_name else "")
            + task_desc + "\n"
            + (f"可以带表情：从这些里挑 1-2 个放在句尾或句中，像真人顺手点的：{bili_emoji.menu(8)}\n"
               "只许用上面列出来的写法，别自己编表情名字；不想用也可以不用。\n"
               if bili_emoji is not None else "")
            + "你写出来的评论要和你的打分一致（高分就真诚夸，低分就客气但克制）。\n"
            + (f"【别写成这样】评论区已经看腻了这套：「这期视频讲的是…」「看下来是讲…」"
               f"「我记下了」「这条我认」「本鱼最喜欢…」、自我介绍、结尾「总之/综上」、感叹号堆一堆。"
               f"命中任何一条就算白写。\n"
               + (f"【这几条开头你用过，别再用】{'/'.join(self._recent_comment_openings(4))}\n"
                  if self._recent_comment_openings(4) else "")
               + bili_style.examples_block() + "\n"
               + f"【这次换个切入角度】{bili_style.opening_hint()}\n"
               f"【语气】{bili_style.tone_hint()}\n"
               f"【长度】15-60 字，超过 60 字要砍\n"
               if bili_style is not None else "")
            + "先在心里过一遍（一句话，不发表），再写要发出去的评论。\n"
            "严格输出两行：\n想法：...\n评论：..."
        )
        # 第六路：能看图就带着拼图一起问；模型不支持图片就退回纯文字（只试一次，本轮不再试）
        frames_meta = mat.get("frames") or {}
        frame_path = frames_meta.get("montage") or ""
        attach_frames = bool(self._vision_ok and self.cfg.get("use_frames", True) and frame_path)
        resp = None
        if attach_frames:
            try:
                resp = await provider.text_chat(
                    prompt=prompt
                    + f"\n（附了一张 {frames_meta.get('count', 0)} 格画面拼图，"
                    "从左到右、从上到下按时间排；用得上就看，用不上忽略。）",
                    system_prompt=SYSTEM_HINT,
                    image_urls=[frame_path],
                )
                bill_llm("bili_comment", resp)
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 模型看不了图，这次退回纯文字：{exc}")
                self._vision_ok = False
                resp = None
        if resp is None:
            resp = await provider.text_chat(prompt=prompt, system_prompt=SYSTEM_HINT)
            bill_llm("bili_comment", resp)
        raw = (resp.completion_text or "").strip()
        if not raw:
            logger.warning("[bili] 模型没有返回内容")
            return False
        think, comment_text = raw, raw
        m1 = re.search(r"想法[:：]\s*(.+)", raw)
        m2 = re.search(r"评论[:：]\s*([\s\S]+)", raw)
        if m1:
            think = m1.group(1).strip()
        if m2:
            comment_text = m2.group(1).strip()
        # 只要第一条评论：后面的"#编号"、空行、再来一个"评论："都不算
        comment_text = re.split(r"\n\s*(?:#|评论[:：])", comment_text)[0].strip()
        comment_text = comment_text.split("\n\n")[0].strip()
        comment_text = comment_text.strip("`*-# ") 
        comment_body = comment_text
        if at_prefix:
            comment_body = (comment_text.replace(at_prefix.strip(), "", 1).lstrip()
                            if comment_text.startswith(at_prefix.strip()) else comment_text)
            if at_name not in comment_text:
                comment_text = at_prefix + comment_text
        logger.info(f"[bili] 想法: {think}\n[bili] 评论: {comment_text}")

        # 八股检测：命中就让它重写一次，别在评论区留模板腔
        if bili_style is not None:
            recent_heads = self._recent_comment_openings()
            hits = bili_style.check(comment_body, recent_heads)
            max_chars = int(self.cfg.get("max_comment_chars", 60))
            if hits or bili_style.too_long(comment_body, max_chars):
                if not hits:
                    hits = [f"太长（{len(comment_body)} 字 > {max_chars}）"]
                logger.info(f"[bili] 八股命中（{hits[:2]}），让它重写")
                try:
                    resp2 = await provider.text_chat(
                        prompt=(bili_style.compress_prompt(comment_body, max_chars)
                                if bili_style.too_long(comment_body, max_chars)
                                else bili_style.rewrite_prompt(comment_body, hits)),
                        system_prompt=SYSTEM_HINT,
                    )
                    bill_llm("bili_rewrite", resp2)
                    new = re.sub(r"^评论[:：]\s*", "", (resp2.completion_text or "").strip()).strip()
                    new = new.strip('"“”')
                    if new and not bili_style.check(new) and not bili_style.too_long(new, max_chars):
                        comment_body = new
                        comment_text = (at_prefix + new).strip() if at_prefix else new
                        logger.info(f"[bili] 重写后: {comment_text}")
                    else:
                        logger.info("[bili] 重写仍不合格，保留原样")
                except Exception as exc:  # noqa: BLE001
                    logger.warning(f"[bili] 重写失败: {exc}")
            # 最后一道闸：不管模型怎么写，超长就砍到一句话
            before = len(comment_body)
            comment_body = self._enforce_length(comment_body, max_chars)
            if len(comment_body) != before:
                logger.info(f"[bili] 太长（{before} 字）→ 截到 {len(comment_body)} 字")
                comment_text = (at_prefix + comment_body).strip() if at_prefix else comment_body

        posted: list[str] = []
        min_score = float(self.cfg.get("min_comment_score", 4.0))
        if self.cfg.get("post_comment") and score >= min_score:
            web_text = (at_prefix + comment_body).strip() if at_prefix else comment_body
            ok = await asyncio.to_thread(self._web_comment, bvid, web_text)
            posted.append("评论已发" if ok else "评论没发出去")
            if ok and at_prefix:
                self.cfg["last_at_ts"] = time.time()
                self.cfg["at_count"] = int(self.cfg.get("at_count") or 0) + 1
                logger.info(f"[bili] 这条带 @（今天第 {self.cfg['at_count']} 次）")
        elif self.cfg.get("post_comment"):
            logger.info(f"[bili] 打分 {score:.1f} 低于门槛 {min_score:.0f}，这条只看不发")
        # 评论就只当评论：不再把评论内容转成动态（动态只留给每天那本日记）

        link = f"https://www.bilibili.com/video/{bvid}"
        # 刷B站不再往 QQ 汇报，想分享就在评论区 @ 他（mention 已经带上了）
        logger.info(f"[bili] 本轮完成：《{title}》 {link} | {' '.join(posted) or '只看没发'}")

        # 只有被手动叫去刷（target 传进来）时才回一条结果，自动刷不打扰
        if target:
            msg = f"刷完了：《{title}》\n{link}"
            if posted:
                msg += "\n" + " ".join(posted) + "：" + comment_text
            msg = "\n".join(line.rstrip("。") for line in msg.split("\n"))
            try:
                sent = await self.context.send_message(target, MessageChain([Plain(msg)]))
                if not sent:
                    logger.warning("[bili] 消息没发出去（目标会话不在线？）")
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 消息发送失败（可能没有平台在线）: {exc!r}")

        # 顺手回一条别人的评论（走同一个评论接口，root/parent 指过去）
        if random.random() < float(self.cfg.get("reply_comment_probability", 0.3)) and comments:
            try:
                target_text = comments[0][:80]
                resp2 = await provider.text_chat(
                    prompt=f"评论区有人说：「{target_text}」。\n"
                           "用一两句话回他，友善、口语，不要带 @，不要客套。",
                    system_prompt=SYSTEM_HINT,
                )
                bill_llm("bili_reply", resp2)
                rtext = re.sub(r"^@\S+\s*", "", (resp2.completion_text or "").strip())
                if rtext:
                    r = await asyncio.to_thread(
                        bili_api.reply_to_comment, bvid, target_text, rtext)
                    if r.get("code") == 0:
                        await asyncio.to_thread(
                            self._mem_event, "bili", f"回复了别人的评论「{target_text[:40]}」：{rtext[:60]}")
                        logger.info(f"[bili] 已回复评论：{rtext[:30]}")
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[bili] 回复别人评论失败: {exc}")

        # 从视频里学点东西：结构化知识 + 短事实
        await self._learn_from(title, owner, comments, material_brief, bvid)

        # 记品味：一次打分就是一次喜好的微调（高分加深喜欢，低分加深厌恶）
        await asyncio.to_thread(self._update_pref, topic, (score - 5.0) * 0.35)
        await asyncio.to_thread(
            self._mem_event, "bili",
            f"看了《{title}》（UP：{owner}｜{topic}类），打分 {score:.0f}/10：{score_reason}"
            + ("，点了赞" if like else "") + ("，收藏了" if collect else "")
            + (f"；留了评论：{comment_text[:100]}" if comment_text else ""),
        )

        await asyncio.to_thread(self._mark_seen, bvid)
        # 记下最后一个视频：发现流拿它当“相关推荐”的种子
        self.cfg["last_bvid"] = bvid
        self._save_cfg()
        self._count_today += 1
        self._last_watch_ts = time.time()
        # 本地笔记：只读模式下这就是她的"本子"
        if self.cfg.get("notes_enabled", True):
            when = time.strftime("%H:%M")
            line = f"- **{when}** 《{title[:40]}》（{owner or '未知UP'}）｜{topic}｜{score:.0f}/10"
            if comment_text:
                line += f"\n  - 本来想说：{comment_text[:70]}"
            await asyncio.to_thread(self._note, line)
        logger.info(f"[bili] 看完《{title}》-> {think}")
        return True
