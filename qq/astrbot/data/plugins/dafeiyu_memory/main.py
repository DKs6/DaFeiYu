"""长期记忆：把日子记下来，几年之后也还在。

存三样东西（SQLite，`data/plugin_data/dafeiyu_memory/memory.db`）：
- events：发生过的事（谁说了什么、在B站看了什么、发了什么评论），保留最近 120 天；
- days：一天一条的汇总（那天的日记正文 + 数据），**永久保留**——原始事件滚掉之后靠它回忆；
- facts：从事件里提炼出来的长期事实（"他喜欢鸣潮""他在部署一个QQ机器人"），永久保留。

每次请求前，挑若干条 facts + 最近几条 events + （问到某天时的）day 记录塞进 system prompt，所以：
- 重启 AstrBot、/reset 清上下文，记忆都还在；
- 别的插件（比如 dafeiyu_bili）也能往 events / days 里写，她聊天时会想起来。

命令：/记忆、/记住 <内容>、/忘记 <编号>
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import re
import sqlite3
import sys
import time
from contextlib import closing, contextmanager
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star
from astrbot.core.utils.astrbot_path import get_astrbot_data_path

try:
    # AstrBot 4.20+：动态内容按「本轮临时 part」注入，不写 system prompt。
    # system 是消息数组第一条，每轮改它等于把后面整段历史的前缀缓存全废掉。
    from astrbot.core.agent.message import TextPart
except Exception:  # noqa: BLE001
    TextPart = None

try:
    import numpy as np
except Exception:  # noqa: BLE001
    np = None

# 心情模块（qq/scripts/mood.py）
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
try:
    import mood  # noqa: E402
except Exception as _exc:  # noqa: BLE001
    mood = None
    logger.warning(f"[memory] 心情模块不可用: {_exc}")

try:
    import ledger  # noqa: E402  账本（qq/scripts/ledger.py）
except Exception as _exc:  # noqa: BLE001
    ledger = None
    logger.warning(f"[memory] 账本模块不可用: {_exc}")

try:
    import fts_zh  # noqa: E402  中文二字组 FTS（qq/scripts/fts_zh.py）
except Exception as _exc:  # noqa: BLE001
    fts_zh = None
    logger.warning(f"[memory] 中文检索模块不可用，日记只能按日期翻: {_exc}")

# ---- 注入方式（P0-A）----
# temp   = 挂到本轮用户消息后面（extra_user_content_parts + mark_as_temp），
#          system prompt 与对话历史保持稳定，DeepSeek 前缀缓存才能命中；
# system = 老做法，拼进 req.system_prompt（每轮变 → 缓存全灭），留作回滚。
MEMORY_TAG = "【大肥鱼记忆】"
INJECTION_MODE_DEFAULT = "temp"

MOOD_JUDGE_SYSTEM = "你是情绪判断器，只输出一行 JSON，不要解释。"

FACT_LIMIT = 24          # 兼容旧常量（现在注入走召回排序）
EVENT_RECENT = 6         # 最近事件条数
SUMMARIZE_EVERY = 20     # 每 N 条用户消息提炼一次
SUMMARIZE_BATCH = 40     # 一次提炼最多喂多少条事件
SUMMARIZE_CHAR_BUDGET = 6000   # 一次提炼的字符上限，防停机后攒太多把上下文撑爆
SUMMARIZE_BACKOFF_MAX = 3600   # 提炼失败退避上限（秒）：5→10→20→40→60 分钟
MAX_EVENTS = 20000       # 安全上限，防止哪天写飞；正常滚动靠 RAW_KEEP_DAYS
RAW_KEEP_DAYS = 120      # 原始事件留 120 天；更早的只剩 days（日汇总，永久）

# ---- 记忆鲜活度（P0：会淡忘的记忆）----
FACT_HALF_LIFE_DAYS = 30.0   # 事实鲜活度半衰期：30 天掉一半
KNOW_HALF_LIFE_DAYS = 60.0   # 知识衰减慢一点
FACT_INJECT_LIMIT = 8        # 一次最多注入几条事实
FACT_INJECT_CHARS = 600      # 注入总字数上限（P0 从 800 收紧）
FACT_MIN_REL = 0.06         # 相关度低于这个值就不注入，别占预算
FACT_CORE_LIMIT = 2          # 每次额外注入几条「记牢的」（约定/高重要度）
FACT_PINNED_KINDS = ("self", "persona", "rule", "约定")
# 这些 kind 不再进事实召回：diary 是日记摘要，learn 是 B 站知识副本，
# self 是人设的镜像（persona.md 已经常驻），留着只会重复占位置。
FACT_RECALL_EXCLUDE_KINDS = ("diary", "learn", "self")
FACT_RECALL_EXCLUDE_PREFIX = "我的人设改了一句"
DEFAULT_OWNER_ID = "2868452967"

# 少量关系场景的同义扩展：中文没有空格，纯 2-gram 对「称呼/叫」这类改写无能为力。
QUERY_ALIASES = {
    "称呼": ("叫我", "喊我"),
    "b站号": ("b站账号",),
    "生日": ("出生",),
}
# 知识检索里这些词太泛，命中「今天/什么」不代表聊到了相关知识
KNOW_STOP_WORDS = {
    "今天", "昨天", "现在", "什么", "怎么", "可以", "一个", "这个", "那个",
    "我们", "他们", "自己", "时候", "还是", "就是", "没有", "因为", "所以",
    "如果", "但是", "真的", "感觉", "觉得", "知道", "一下", "有点", "这么",
    "那么", "然后", "而且", "不过", "已经", "还有", "其实", "的话", "东西",
    "事情", "问题", "之前", "以后", "开始", "不是", "这样", "那样", "我的",
}

SUMMARIZE_SYSTEM = (
    "你是记忆整理器。从对话片段里提炼长期有用的信息，只输出一个 JSON 数组，不要解释。\n"
    "每条是一个对象："
    '{"key":"对象.方面","text":"一句话，30字以内","importance":0.0到1.0,'
    '"confidence":0.0到1.0,"about":"他/我们"}。\n'
    "规则：\n"
    "1) 只记对方说的、或你们共同经历/你答应过的事，不要编；\n"
    "2) 会变的事必须带 key（如 主人.早餐、约定.周末），key 只写对象和方面，不写具体的值；\n"
    "3) importance：约定/称呼/关系/生日/健康 0.8-1.0，喜好 0.5-0.7，琐事 0.2-0.4；\n"
    "4) confidence 低于 0.6 的不要输出；\n"
    "5) 最多 6 条；没有新信息就输出 []。"
)

# ---- P1 语义检索 ----
FACT_SEM_MIN_COS = 0.45       # 低于这个余弦就不算语义命中
FACT_SEM_WEIGHT = 0.95        # 语义归一化后最多顶到 0.95
FACT_SEM_CACHE = 256           # query 向量缓存条数
EMBED_INDEX_KINDS = ("chat", "us", "约定")
EMBED_MAX_PER_RUN = 32         # 每轮最多补多少条向量

# ---- P1 实体卡 ----
ENTITY_BOOST = 0.12            # 事实命中实体的加分
ENTITY_SEEDS = (
    ("主人", "他,主人,老公,宝宝,笨蛋", "person",
     "他；喜欢火羽和鸣潮；B站号云烟漫天ing"),
    ("大肥鱼", "大肥鱼,肥鱼,鱼鱼,鲸鲸", "self",
     "蓝白鲸鱼娘，住机房鱼缸，爱吃原味小鱼干"),
    ("火羽", "火羽,Vtube,虚拟主播", "streamer",
     "他常看的虚拟主播"),
    ("鸣潮", "鸣潮,潮汐,Wuthering Waves", "game",
     "他在玩的游戏，收藏了很多生日会/剧情"),
    ("B站", "B站,bilibili,b站", "platform",
     "她刷视频、学习、写评论的地方"),
    ("B站号", "云烟漫天ing,B站账号,B站号", "account",
     "云烟漫天ing，现在是「我们俩的号」"),
    ("Java", "Java,Java课", "topic",
     "他最近在看的 Java 课程"),
)

# ---- P1 00:00 的梦 ----
DREAM_MAX_NARRATIVES = 5
DREAM_SYSTEM = (
    "你是「大肥鱼」，一条住在机房鱼缸里的鲸鱼娘。现在是深夜，你在整理昨天的记忆。\n"
    "看昨天的日记、经历和他新说的话，挑真正值得记住的，写成 3-5 条第一人称叙事。\n"
    "要求：每条 15-50 字；像自己心里的话，不要流水账；不要编没发生的事；\n"
    "如果有「第一次」「答应」「和好」「生日」这种节点，把 milestone 设为 true。\n"
    "再给昨天出现过的实体更新一句摘要（没有就留空）。\n"
    "只输出一个 JSON 对象，不要解释：\n"
    '{"narratives":[{"text":"...","importance":0.0到1.0,"milestone":false}],'
    '"entities":[{"name":"火羽","summary":"一句摘要"}]}'
)


class Memory(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}
        self.db_path = Path(__file__).resolve().parents[5] / "self" / "memory" / "memory.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._pending_msgs = 0
        self._task: asyncio.Task | None = None
        self._summarize_fail_until = 0.0
        self._summarize_fail_streak = 0
        self._reviews_today = 0
        self._review_date = ""
        self._last_mood_judge = 0.0
        self._qvec_cache: dict[str, tuple[str, object]] = {}
        self._embedding_warned = False
        self._dreaming = False
        try:
            self._register_web_apis()
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 注册管理页 API 失败: {exc}")

    # ---------- 心情（P1） ----------
    TONE_WORDS = {
        "sarcastic": "嘲讽", "coquettish": "撒娇", "tired": "疲惫",
        "excited": "兴奋", "gentle": "温柔", "annoyed": "不耐烦",
        "serious": "认真", "calm": "平静",
    }

    def _recent_tone(self, minutes: int = 60) -> str:
        """最近一句语音是什么语气（由 dafeiyu_voice 写进 tone_log）。"""
        try:
            import sqlite3

            since = time.time() - minutes * 60
            with closing(sqlite3.connect(self.db_path, timeout=10)) as conn:
                row = conn.execute(
                    "SELECT tone FROM tone_log WHERE ts >= ? ORDER BY id DESC LIMIT 1",
                    (since,)).fetchone()
            return self.TONE_WORDS.get((row[0] if row else "") or "", "")
        except Exception:  # noqa: BLE001
            return ""

    def _mood_hint(self) -> str:
        if mood is None:
            return ""
        try:
            line = mood.hint(self.db_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 读心情失败: {exc}")
            line = ""
        tone = self._recent_tone()
        if tone and tone != "平静":
            extra = f"（刚才那句话说得有点{tone}）"
            line = (line + extra) if line else f"【此刻的心情】{extra}"
        return line

    def _mood_state(self) -> dict:
        if mood is None:
            return {"value": 70.0, "emotions": {}, "reason": ""}
        return mood.get_state(self.db_path)

    async def _judge_mood(self, user_text: str, reply_text: str) -> None:
        """每轮聊完，用一次很短的调用判断心情往哪走；没把握就不记。"""
        if mood is None or not self.config.get("mood_enabled", True):
            return
        if ledger is not None and ledger.over_budget():
            # 日预算烧完：心情判断是「锦上添花」，先停它，别停聊天
            return
        now = time.time()
        if now - self._last_mood_judge < 20:      # 多轮连发时别每句都判
            return
        self._last_mood_judge = now
        provider = self.context.get_using_provider()
        if not provider or not reply_text:
            return
        try:
            resp = await provider.text_chat(
                prompt=(
                    f"对方说：{user_text[:300]}\n"
                    f"你回：{reply_text[:400]}\n\n"
                    "判断这一轮你的心情往哪走，只输出一行 JSON：\n"
                    '{"delta": -10到10的整数, "emotions": {"开心": -8到8, "踏实": 0, '
                    '"甜蜜": 0, "心疼": 0, "担心": 0, "难过": 0, "吃醋": 0}, '
                    '"reason": "不超过20字", "confidence": 0到1}\n'
                    "规矩：心情下降只能因为心疼、担心或你自己难过；对方惹你生气不算下降。"
                    "没有明显变化就把 delta 和 emotions 都写 0。"
                ),
                system_prompt=MOOD_JUDGE_SYSTEM,
            )
            if ledger is not None:
                ledger.record_usage("mood", resp)
            raw = (resp.completion_text or "").strip()
            m = re.search(r"\{[\s\S]*\}", raw)
            data = json.loads(m.group(0)) if m else {}
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 心情判断失败: {exc}")
            return
        delta = float(data.get("delta") or 0)
        emotions = data.get("emotions") or {}
        conf = float(data.get("confidence") or 0)
        if conf < 0.6:
            logger.info(f"[memory] 心情判断置信度低（{conf:.2f}），只留痕不进嘴")
            return
        if abs(delta) < 0.5 and not any(abs(float(v or 0)) >= 1 for v in emotions.values()):
            return
        try:
            st = await asyncio.to_thread(mood.apply, self.db_path, delta, emotions,
                                         str(data.get("reason") or "")[:60], conf)
            logger.info(f"[memory] 心情 {delta:+.0f} → {st['value']:.0f}"
                        f"（{str(data.get('reason') or '')[:30]}）")
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 写心情失败: {exc}")

    @filter.on_llm_response()
    async def judge_mood(self, event: AstrMessageEvent, resp) -> None:
        try:
            reply = getattr(resp, "completion_text", "") or ""
            await self._judge_mood(event.message_str or "", reply)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 心情钩子异常: {exc}")

    @filter.command("心情")
    async def show_mood(self, event: AstrMessageEvent):
        """看她此刻的心情（/心情 或 /心情 历史）"""
        if mood is None:
            yield event.plain_result("心情模块没加载。")
            return
        st = await asyncio.to_thread(self._mood_state)
        head = f"此刻：{mood.describe(st)}"
        if "历史" not in (event.message_str or ""):
            yield event.plain_result(head)
            return
        rows = await asyncio.to_thread(mood.recent, self.db_path, 10)
        lines = [head, ""]
        for r in rows:
            lines.append(f"{time.strftime('%m-%d %H:%M', time.localtime(r['ts']))} "
                         f"{r['delta']:+.0f} → {r['value']:.0f}  {r['reason'][:30]}")
        yield event.plain_result("\n".join(lines))

    # ---------- 存储 ----------
    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    @contextmanager
    def _db(self):
        """一次操作一个连接，用完必关。

        `with sqlite3.connect(...) as conn` 只提交事务、**不关连接**：Windows 上
        表现为 memory.db 被句柄占着（删不掉、备份要等 GC），句柄也会越积越多。
        这里统一 commit + close；出异常则不提交，关闭时自然回滚。
        """
        conn = self._conn()
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._db() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'chat',
                    text TEXT NOT NULL
                )""")
            # 增量补列：事实键 / 钉住 / 有效 / 重要度 / 访问 / 时态 / 作用域
            facts_cols = {r[1] for r in conn.execute("PRAGMA table_info(facts)")}
            for name, ddl in (
                ("fact_key", "TEXT NOT NULL DEFAULT ''"),
                ("pinned", "INTEGER NOT NULL DEFAULT 0"),
                ("active", "INTEGER NOT NULL DEFAULT 1"),
                ("importance", "REAL NOT NULL DEFAULT 0.5"),
                ("confidence", "REAL NOT NULL DEFAULT 1"),
                ("last_recall_ts", "REAL NOT NULL DEFAULT 0"),
                ("recall_count", "INTEGER NOT NULL DEFAULT 0"),
                ("valid_from", "REAL NOT NULL DEFAULT 0"),
                ("valid_to", "REAL NOT NULL DEFAULT 0"),
                ("superseded_by", "INTEGER NOT NULL DEFAULT 0"),
                ("source", "TEXT NOT NULL DEFAULT ''"),
                ("scope", "TEXT NOT NULL DEFAULT 'owner'"),
                ("speaker", "TEXT NOT NULL DEFAULT ''"),
                ("deleted_at", "REAL NOT NULL DEFAULT 0"),
            ):
                if name not in facts_cols:
                    conn.execute(f"ALTER TABLE facts ADD COLUMN {name} {ddl}")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'chat',
                    text TEXT NOT NULL
                )""")
            event_cols = {r[1] for r in conn.execute("PRAGMA table_info(events)")}
            for name, ddl in (("scope", "TEXT NOT NULL DEFAULT 'owner'"),
                              ("speaker", "TEXT NOT NULL DEFAULT ''")):
                if name not in event_cols:
                    conn.execute(f"ALTER TABLE events ADD COLUMN {name} {ddl}")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS days (
                    day TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    stats TEXT NOT NULL DEFAULT '{}',
                    ts REAL NOT NULL,
                    title TEXT NOT NULL DEFAULT '',
                    tags TEXT NOT NULL DEFAULT '',
                    grams TEXT NOT NULL DEFAULT ''
                )""")
            # 老库补列：标题 / 标签 / 二字组（P1-C 日记三层）
            day_cols = {r[1] for r in conn.execute("PRAGMA table_info(days)")}
            for name, ddl in (("title", "TEXT NOT NULL DEFAULT ''"),
                              ("tags", "TEXT NOT NULL DEFAULT ''"),
                              ("grams", "TEXT NOT NULL DEFAULT ''")):
                if name not in day_cols:
                    conn.execute(f"ALTER TABLE days ADD COLUMN {name} {ddl}")
            # 检索面：标题 + 标签 + 正文的二字组（external content，触发器同步）
            self._ensure_days_fts(conn)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS self_profile (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    updated_at REAL NOT NULL
                )""")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS knowledge (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    bvid TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL DEFAULT '',
                    owner TEXT NOT NULL DEFAULT '',
                    topic TEXT NOT NULL DEFAULT '',
                    points TEXT NOT NULL DEFAULT '',
                    usage TEXT NOT NULL DEFAULT '',
                    stage INTEGER NOT NULL DEFAULT 0,
                    next_review_ts REAL NOT NULL DEFAULT 0
                )""")
            # 老库补列（间隔复习 + 留痕）
            cols = {r[1] for r in conn.execute("PRAGMA table_info(knowledge)")}
            for col, ddl in (
                ("stage", "ALTER TABLE knowledge ADD COLUMN stage INTEGER NOT NULL DEFAULT 0"),
                ("next_review_ts", "ALTER TABLE knowledge ADD COLUMN next_review_ts REAL NOT NULL DEFAULT 0"),
                ("active", "ALTER TABLE knowledge ADD COLUMN active INTEGER NOT NULL DEFAULT 1"),
                ("superseded_by", "ALTER TABLE knowledge ADD COLUMN superseded_by INTEGER NOT NULL DEFAULT 0"),
                ("superseded_at", "ALTER TABLE knowledge ADD COLUMN superseded_at REAL NOT NULL DEFAULT 0"),
            ):
                if col not in cols:
                    conn.execute(ddl)
            conn.execute(
                "UPDATE knowledge SET next_review_ts = ts + 86400 WHERE next_review_ts = 0")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS persona_proposals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    original TEXT NOT NULL,
                    proposed TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'wait'
                )""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_kind ON events(kind)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_scope ON events(scope, ts)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_facts_scope ON facts(scope, active, kind)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_facts_key ON facts(fact_key)")

            # v1 → v2：回填有效区间、重要度、来源、作用域（只跑一次）
            if conn.execute("PRAGMA user_version").fetchone()[0] < 2:
                conn.execute("UPDATE facts SET valid_from=ts WHERE valid_from=0")
                conn.execute("UPDATE facts SET source=kind WHERE source=''")
                conn.execute("UPDATE facts SET scope='owner' WHERE scope=''")
                conn.execute("UPDATE events SET scope='owner' WHERE scope=''")
                conn.execute(
                    "UPDATE facts SET importance=0.85"
                    " WHERE importance=0.5 AND (pinned=1 OR kind IN ('self','约定')"
                    " OR fact_key<>'')")
                conn.execute("PRAGMA user_version=2")

            # v2 → v3：实体卡 / 事实-实体关联 / 叙事 / 向量 / 梦的运行记录
            conn.execute("""
                CREATE TABLE IF NOT EXISTS entities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    aliases TEXT NOT NULL DEFAULT '',
                    type TEXT NOT NULL DEFAULT 'thing',
                    summary TEXT NOT NULL DEFAULT '',
                    last_seen REAL NOT NULL DEFAULT 0,
                    updated_at REAL NOT NULL DEFAULT 0
                )""")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS fact_entities (
                    fact_id INTEGER NOT NULL,
                    entity_id INTEGER NOT NULL,
                    PRIMARY KEY (fact_id, entity_id)
                )""")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS narratives (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    day TEXT NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'day',
                    text TEXT NOT NULL,
                    importance REAL NOT NULL DEFAULT 0.5,
                    ts REAL NOT NULL
                )""")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS dream_runs (
                    day TEXT PRIMARY KEY,
                    ts REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'done'
                )""")
            # 提炼的待处理批次（P1-D）：取走就先落盘，成功才删。
            # 中途崩溃/模型报错时，下一轮从 pending 重试，不会白丢一批对话。
            conn.execute("""
                CREATE TABLE IF NOT EXISTS pending_summary (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    ts REAL NOT NULL,
                    scope TEXT NOT NULL DEFAULT 'owner',
                    payload TEXT NOT NULL DEFAULT '[]'
                )""")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS fact_vectors (
                    fact_id INTEGER PRIMARY KEY,
                    dim INTEGER NOT NULL,
                    vec BLOB NOT NULL,
                    model TEXT NOT NULL DEFAULT '',
                    updated_at REAL NOT NULL
                )""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_narratives_day ON narratives(day)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_fact_entities_entity"
                         " ON fact_entities(entity_id)")
            self._seed_entities(conn)
            if conn.execute("PRAGMA user_version").fetchone()[0] < 3:
                self._link_all_facts(conn)
                conn.execute("PRAGMA user_version=3")

            # v3 → v4：补旧数据的 valid_to（旧代码只把 active 置 0，没有写失效时间）
            if conn.execute("PRAGMA user_version").fetchone()[0] < 4:
                conn.execute("""
                    UPDATE facts SET valid_to = COALESCE((
                        SELECT n.valid_from FROM facts n
                        WHERE n.fact_key <> '' AND n.fact_key = facts.fact_key
                          AND n.id > facts.id AND n.valid_from > 0
                        ORDER BY n.id LIMIT 1
                    ), valid_to)
                    WHERE COALESCE(active,1)=0 AND COALESCE(valid_to,0)=0
                      AND COALESCE(deleted_at,0)=0 AND fact_key <> ''""")
                conn.execute("PRAGMA user_version=4")

            # v4 → v5：日记三层（P1-C）——补标题/标签/二字组，重建 FTS
            if conn.execute("PRAGMA user_version").fetchone()[0] < 5:
                # 回填前先拆触发器：UPDATE 会拿旧 grams 去发 FTS 'delete'，
                # 而旧行从没进过索引，值对不上会污染索引
                conn.executescript(
                    "DROP TRIGGER IF EXISTS days_ai;"
                    "DROP TRIGGER IF EXISTS days_ad;"
                    "DROP TRIGGER IF EXISTS days_au;")
                if fts_zh is not None:
                    for day, text, title, tags in conn.execute(
                            "SELECT day, text, COALESCE(title,''), COALESCE(tags,'')"
                            " FROM days").fetchall():
                        t = (title or "").strip() or self.derive_title(text)
                        tag_line = (tags or "").strip() or "、".join(self._day_tags(text))
                        conn.execute(
                            "UPDATE days SET title=?, tags=?, grams=? WHERE day=?",
                            (t, tag_line, fts_zh.bigrams(f"{t} {tag_line} {text}"), day))
                self._ensure_days_fts(conn, rebuild=True)
                conn.execute("PRAGMA user_version=5")

    DAYS_TRIGGERS = """
        CREATE TRIGGER IF NOT EXISTS days_ai AFTER INSERT ON days BEGIN
            INSERT INTO days_fts(rowid, grams, title, text)
            VALUES (new.rowid, new.grams, new.title, new.text);
        END;
        CREATE TRIGGER IF NOT EXISTS days_ad AFTER DELETE ON days BEGIN
            INSERT INTO days_fts(days_fts, rowid, grams, title, text)
            VALUES ('delete', old.rowid, old.grams, old.title, old.text);
        END;
        CREATE TRIGGER IF NOT EXISTS days_au AFTER UPDATE ON days BEGIN
            INSERT INTO days_fts(days_fts, rowid, grams, title, text)
            VALUES ('delete', old.rowid, old.grams, old.title, old.text);
            INSERT INTO days_fts(rowid, grams, title, text)
            VALUES (new.rowid, new.grams, new.title, new.text);
        END;
    """

    def _ensure_days_fts(self, conn: sqlite3.Connection, rebuild: bool = False) -> None:
        """建/修日记全文索引（external content，触发器自动同步）。

        rows 的 grams 列必须已经在 days 表里；rebuild 用于首次建索引和回填之后。
        """
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS days_fts USING fts5(
                grams, title, text,
                tokenize='unicode61',
                content='days', content_rowid='rowid'
            )""")
        conn.executescript(self.DAYS_TRIGGERS)
        if rebuild:
            conn.execute("INSERT INTO days_fts(days_fts) VALUES('rebuild')")

    @staticmethod
    def _seed_entities(conn: sqlite3.Connection) -> None:
        for name, aliases, typ, summary in ENTITY_SEEDS:
            conn.execute(
                "INSERT INTO entities(name, aliases, type, summary) VALUES (?,?,?,?)"
                " ON CONFLICT(name) DO UPDATE SET aliases=excluded.aliases,"
                " type=excluded.type", (name, aliases, typ, summary))
            # 只补空摘要；dream 写过的不要被种子覆盖
            conn.execute(
                "UPDATE entities SET summary=? WHERE name=? AND summary=''",
                (summary, name))

    @staticmethod
    def _link_fact(conn: sqlite3.Connection, fact_id: int, text: str, key: str = "") -> None:
        hay = f"{text or ''} {key or ''}".lower()
        if not hay.strip():
            return
        now = time.time()
        for eid, name, aliases in conn.execute(
                "SELECT id, name, aliases FROM entities").fetchall():
            forms = [name] + [a.strip() for a in (aliases or "").split(",") if a.strip()]
            if any(len(f) >= 2 and f.lower() in hay for f in forms):
                conn.execute(
                    "INSERT OR IGNORE INTO fact_entities(fact_id, entity_id) VALUES (?,?)",
                    (fact_id, eid))
                conn.execute("UPDATE entities SET last_seen=? WHERE id=?", (now, eid))

    def _link_all_facts(self, conn: sqlite3.Connection) -> None:
        rows = conn.execute(
            "SELECT id, text, COALESCE(fact_key,'') FROM facts"
            " WHERE COALESCE(active,1)=1"
            " AND COALESCE(kind,'chat') NOT IN ('diary','learn','self')").fetchall()
        for fid, text, key in rows:
            self._link_fact(conn, fid, text, key)

    def add_event(self, kind: str, text: str, scope: str = "owner", speaker: str = "") -> None:
        text = (text or "").strip()[:500]
        if not text:
            return
        with self._db() as conn:
            conn.execute(
                "INSERT INTO events(ts, kind, text, scope, speaker) VALUES (?,?,?,?,?)",
                (time.time(), kind, text, (scope or "owner")[:40], (speaker or "")[:40]))
            conn.execute(
                "DELETE FROM events WHERE id <= (SELECT MAX(id) - ? FROM events)", (MAX_EVENTS,)
            )
            # 更早的原始事件删掉（日汇总 days 永久保留，所以"那天干了什么"不会丢）
            conn.execute("DELETE FROM events WHERE ts < ?", (time.time() - RAW_KEEP_DAYS * 86400,))

    def add_fact(self, text: str, kind: str = "chat", fact_key: str = "",
                 importance: float | None = None, confidence: float = 1.0,
                 source: str = "", scope: str = "owner", speaker: str = "") -> bool:
        text = (text or "").strip()[:200]
        if not text:
            return False
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 1.0
        if confidence < 0.6:          # 没把握的事不写进长期事实
            return False
        key = re.sub(r"\s+", "", fact_key or "")[:40]
        kind = (kind or "chat").strip()[:20] or "chat"
        scope = (scope or "owner").strip()[:40] or "owner"
        speaker = (speaker or "").strip()[:40]
        pinned = 1 if kind in FACT_PINNED_KINDS else 0
        if importance is None:
            if key or kind in ("约定", "us"):
                importance = 0.85
            elif kind == "chat":
                importance = 0.6
            else:
                importance = 0.5
        try:
            importance = max(0.0, min(1.0, float(importance)))
        except (TypeError, ValueError):
            importance = 0.5
        now = time.time()
        with self._db() as conn:
            exists = conn.execute(
                "SELECT 1 FROM facts WHERE text=? AND COALESCE(active,1)=1 AND scope=?",
                (text, scope)).fetchone()
            if exists:
                return False
            cur = conn.execute(
                "INSERT INTO facts(ts, kind, text, fact_key, pinned, active, importance,"
                " confidence, valid_from, source, scope, speaker)"
                " VALUES (?,?,?,?,?,1,?,?,?,?,?,?)",
                (now, kind, text, key, pinned, importance, confidence, now,
                 (source or kind)[:20], scope, speaker))
            new_id = int(cur.lastrowid)
            if key:
                # 同一件事只留最新：旧的标失效但保留（可查、可恢复）
                conn.execute(
                    "UPDATE facts SET active=0, valid_to=?, superseded_by=?"
                    " WHERE fact_key=? AND COALESCE(active,1)=1 AND scope=? AND id<>?",
                    (now, new_id, key, scope, new_id))
            self._link_fact(conn, new_id, text, key)
        return True

    # ---------- 记忆的控制面（P0）：软删除 / 回收站 / 最近列表 ----------
    def forget_fact(self, fid: int, scope: str = "owner") -> bool:
        with self._db() as conn:
            cur = conn.execute(
                "UPDATE facts SET active=0, deleted_at=? WHERE id=?"
                " AND COALESCE(active,1)=1 AND (scope=? OR scope='')",
                (time.time(), fid, scope))
            return cur.rowcount > 0

    def restore_fact(self, fid: int, scope: str = "owner") -> bool:
        with self._db() as conn:
            cur = conn.execute(
                "UPDATE facts SET active=1, deleted_at=0, valid_to=0"
                " WHERE id=? AND COALESCE(deleted_at,0)>0 AND (scope=? OR scope='')",
                (fid, scope))
            return cur.rowcount > 0

    def trash_facts(self, scope: str = "owner", limit: int = 10) -> list[dict]:
        with self._db() as conn:
            rows = conn.execute(
                "SELECT id, text, deleted_at FROM facts"
                " WHERE COALESCE(deleted_at,0)>0 AND (scope=? OR scope='')"
                " ORDER BY deleted_at DESC LIMIT ?", (scope, limit)).fetchall()
        return [{"id": r[0], "text": r[1], "deleted_at": r[2]} for r in rows]

    def recent_fact_rows(self, limit: int = 20) -> list[dict]:
        with self._db() as conn:
            rows = conn.execute(
                "SELECT id, text, kind, COALESCE(fact_key,'') FROM facts"
                " WHERE COALESCE(active,1)=1 AND COALESCE(deleted_at,0)=0"
                " AND COALESCE(kind,'chat') NOT IN ('diary','learn','self')"
                " AND text NOT LIKE ? ORDER BY id DESC LIMIT ?",
                (FACT_RECALL_EXCLUDE_PREFIX + "%", limit)).fetchall()
        return [{"id": r[0], "text": r[1], "kind": r[2], "key": r[3]} for r in rows]

    # ---------- 召回（P0 v2）----------
    # 旧实现先取最近 400 条再排序，结果被 1664 条 B 站知识副本灌满，
    # 39 条关系事实里 34 条永远进不了候选。现在改成：
    #   候选分层（关系事实全量，排除 diary/learn/self）+ IDF 加权 + fact_key 匹配
    #   + 相关度阈值（不相关不占预算）+ 同键/近重复去重 + 访问统计。

    @staticmethod
    def _freshness(ts: float, half_life_days: float) -> float:
        age_days = max(0.0, (time.time() - (ts or 0)) / 86400.0)
        return 0.5 ** (age_days / max(1e-6, half_life_days))

    @staticmethod
    def _tokens(text: str) -> set[str]:
        """中文 2-gram + 英文/数字词。

        不要把「含虚词」的 bigram 直接丢掉：那样「说过」「可爱」「就是」都会被误杀，
        短句直接变成空 token。虚词的权重交给 IDF 去压。
        """
        t = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", (text or "").lower())
        out: set[str] = set()
        for seg in re.findall(r"[\u4e00-\u9fa5]+", t):
            if len(seg) == 1:
                out.add(seg)
            else:
                out.update(seg[i:i + 2] for i in range(len(seg) - 1))
        out.update(w for w in re.findall(r"[a-z0-9]{2,}", t))
        return out

    @staticmethod
    def _idf(records: list[dict]) -> dict[str, float]:
        df: dict[str, int] = {}
        for rec in records:
            for g in rec["tokens"] | rec["key_tokens"]:
                df[g] = df.get(g, 0) + 1
        n = max(1, len(records))
        return {g: math.log((n + 1) / (c + 0.5)) for g, c in df.items()}

    @staticmethod
    def _overlap(q: set[str], doc: set[str], idf: dict[str, float]) -> float:
        if not q:
            return 0.0
        default = math.log(2.0) * 4.0
        total = sum(idf.get(g, default) for g in q) or 1.0
        return sum(idf.get(g, default) for g in (q & doc)) / total

    @staticmethod
    def _norm_text(text: str) -> str:
        return re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", (text or "").lower())

    # ---------- P1 语义检索（复用 AstrBot 的 Embedding Provider）----------
    def _embedding_provider(self):
        try:
            providers = self.context.get_all_embedding_providers()
        except Exception as exc:  # noqa: BLE001
            if not self._embedding_warned:
                logger.warning(f"[memory] 取 Embedding Provider 失败: {exc}")
                self._embedding_warned = True
            return None
        if not providers:
            return None
        pid = str(self.config.get("embedding_provider_id") or "").strip()
        if pid:
            for p in providers:
                try:
                    if p.meta().id == pid:
                        return p
                except Exception:  # noqa: BLE001
                    continue
            if not self._embedding_warned:
                logger.warning(f"[memory] 找不到 embedding_provider_id={pid}，用第一个可用的")
                self._embedding_warned = True
        return providers[0]

    async def _embed_text(self, text: str):
        if np is None or not (text or "").strip():
            return None
        provider = self._embedding_provider()
        if not provider:
            return None
        try:
            raw = await provider.get_embedding(text[:2000])
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] embedding 失败: {exc}")
            return None
        arr = np.asarray(raw, dtype=np.float32)
        norm = float(np.linalg.norm(arr))
        if not np.isfinite(norm) or norm <= 0:
            return None
        return arr / norm

    async def _query_embedding(self, query: str):
        if np is None or not (query or "").strip():
            return None
        provider = self._embedding_provider()
        if not provider:
            return None
        try:
            key = f"{provider.meta().id}:{provider.get_model()}:{query.strip()[:120]}"
        except Exception:  # noqa: BLE001
            key = query.strip()[:120]
        cached = self._qvec_cache.get(key)
        if cached is not None:
            return cached[1]
        vec = await self._embed_text(query)
        if vec is not None:
            if len(self._qvec_cache) >= FACT_SEM_CACHE:
                self._qvec_cache.clear()
            self._qvec_cache[key] = (key, vec)
        return vec

    async def _index_pending_facts(self) -> int:
        """把还没向量的事实补上；没有 Embedding Provider 就安静跳过。"""
        provider = self._embedding_provider()
        if provider is None or np is None:
            return 0
        marks = ",".join("?" * len(EMBED_INDEX_KINDS))
        with self._db() as conn:
            rows = conn.execute(
                f"SELECT f.id, f.text FROM facts f"
                f" LEFT JOIN fact_vectors v ON v.fact_id=f.id"
                f" WHERE v.fact_id IS NULL AND COALESCE(f.active,1)=1"
                f" AND COALESCE(f.deleted_at,0)=0"
                f" AND COALESCE(f.kind,'chat') IN ({marks})"
                f" ORDER BY f.id DESC LIMIT ?",
                (*EMBED_INDEX_KINDS, EMBED_MAX_PER_RUN)).fetchall()
        if not rows:
            return 0
        texts = [r[1][:2000] for r in rows]
        vectors = None
        try:
            vectors = await provider.get_embeddings_batch(
                texts, batch_size=8, tasks_limit=1, max_retries=1)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 批量 embedding 失败，改逐条: {exc}")
        if vectors is None:
            vectors = []
            for text in texts:
                try:
                    vectors.append(await provider.get_embedding(text))
                except Exception as exc:  # noqa: BLE001
                    logger.warning(f"[memory] embedding 单条失败: {exc}")
                    vectors.append(None)
        model = ""
        try:
            model = provider.get_model() or ""
        except Exception:  # noqa: BLE001
            pass
        stored = 0
        with self._db() as conn:
            for (fid, _), vec in zip(rows, vectors):
                if not vec:
                    continue
                arr = np.asarray(vec, dtype=np.float32)
                norm = float(np.linalg.norm(arr))
                if not np.isfinite(norm) or norm <= 0:
                    continue
                arr = arr / norm
                conn.execute(
                    "INSERT INTO fact_vectors(fact_id, dim, vec, model, updated_at)"
                    " VALUES (?,?,?,?,?) ON CONFLICT(fact_id) DO UPDATE SET"
                    " dim=excluded.dim, vec=excluded.vec, model=excluded.model,"
                    " updated_at=excluded.updated_at",
                    (fid, int(arr.shape[0]), arr.tobytes(), model, time.time()))
                stored += 1
        if stored:
            logger.info(f"[memory] 向量索引 +{stored}（{model or 'embedding'}）")
        return stored

    async def _embedding_loop(self) -> None:
        await asyncio.sleep(20)
        while True:
            try:
                await self._index_pending_facts()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[memory] 向量索引循环异常: {exc}")
            await asyncio.sleep(300)

    # ---------- P1 实体卡 ----------
    def _match_entities(self, query: str) -> list[dict]:
        q = (query or "").lower()
        if not q:
            return []
        with self._db() as conn:
            rows = conn.execute(
                "SELECT id, name, aliases, type, summary, last_seen FROM entities"
                " ORDER BY id").fetchall()
        out = []
        for eid, name, aliases, typ, summary, last_seen in rows:
            forms = [name] + [a.strip() for a in (aliases or "").split(",") if a.strip()]
            if any(len(f) >= 2 and f.lower() in q for f in forms):
                out.append({"id": eid, "name": name, "type": typ,
                            "aliases": aliases, "summary": summary or "",
                            "last_seen": last_seen or 0})
        return out

    def entity_context(self, query: str, limit: int = 2) -> list[dict]:
        hits = [e for e in self._match_entities(query) if (e.get("summary") or "").strip()]
        return hits[:limit]

    def graph_data(self, limit_edges: int = 80) -> dict:
        """轻量关系图：实体为点，同一事实里共同出现为边。"""
        with self._db() as conn:
            nodes = conn.execute(
                "SELECT e.id, e.name, e.type, e.summary,"
                " COUNT(CASE WHEN f.id IS NOT NULL THEN 1 END) AS n"
                " FROM entities e"
                " LEFT JOIN fact_entities fe ON fe.entity_id=e.id"
                " LEFT JOIN facts f ON f.id=fe.fact_id AND COALESCE(f.active,1)=1"
                " GROUP BY e.id ORDER BY n DESC, e.id").fetchall()
            edges = conn.execute(
                "SELECT a.entity_id, b.entity_id, COUNT(*) AS w"
                " FROM fact_entities a"
                " JOIN fact_entities b ON a.fact_id=b.fact_id AND a.entity_id<b.entity_id"
                " JOIN facts f ON f.id=a.fact_id AND COALESCE(f.active,1)=1"
                " GROUP BY a.entity_id, b.entity_id"
                " ORDER BY w DESC, a.entity_id LIMIT ?", (limit_edges,)).fetchall()
        return {
            "nodes": [{"id": r[0], "name": r[1], "type": r[2],
                       "summary": r[3] or "", "facts": r[4]} for r in nodes],
            "edges": [{"source": r[0], "target": r[1], "weight": r[2]} for r in edges],
        }

    def _rank_facts(self, query: str, scope: str = "owner",
                    limit: int = FACT_INJECT_LIMIT,
                    max_chars: int = FACT_INJECT_CHARS,
                    touch: bool = True, query_vec=None,
                    as_of: float | None = None) -> list[dict]:
        query = query or ""
        # 「昨天/今晚吃了什么」这类问题该翻 days/events，不拿长期事实硬凑。
        if as_of is None and re.search(r"(昨天|昨晚|今天|前天)", query):
            return []
        expanded = query + " " + " ".join(
            alias for trigger, aliases in QUERY_ALIASES.items() if trigger in query.lower()
            for alias in aliases)
        q = self._tokens(expanded)
        if not q:
            return []
        # 「生日是哪天」问的是日期；B 站「生日会」不是答案。
        birthday_q = bool(re.search(r"(生日|出生).*(哪|几号|几月|什么时候)", query))
        kinds = ",".join("?" * len(FACT_RECALL_EXCLUDE_KINDS))
        sql = (
            "SELECT id, ts, kind, text, COALESCE(fact_key,''), COALESCE(pinned,0),"
            " COALESCE(importance,0.5), COALESCE(last_recall_ts,0),"
            " COALESCE(recall_count,0), COALESCE(valid_from,0), COALESCE(valid_to,0)"
            " FROM facts WHERE"
            f" COALESCE(kind,'chat') NOT IN ({kinds})"
            " AND text NOT LIKE ?"
            " AND (scope=? OR scope='')")
        params: list = [*FACT_RECALL_EXCLUDE_KINDS,
                        FACT_RECALL_EXCLUDE_PREFIX + "%", scope]
        if as_of is None:
            sql += " AND COALESCE(active,1)=1 AND COALESCE(deleted_at,0)=0"
        else:
            # 双时态：只看「那个时刻有效」的事实，包括后来被取代的旧版本
            sql += (" AND COALESCE(valid_from,0)<=?"
                    " AND (COALESCE(valid_to,0)=0 OR valid_to>?)"
                    " AND (COALESCE(deleted_at,0)=0 OR deleted_at>?)")
            params += [as_of, as_of, as_of]
        sql += " ORDER BY id DESC LIMIT 2000"
        with self._db() as conn:
            rows = conn.execute(sql, params).fetchall()
        records = []
        for (rid, ts, kind, text, key, pinned, importance, last_recall, count,
             valid_from, valid_to) in rows:
            records.append({
                "id": rid, "ts": ts, "kind": kind, "text": text, "key": key,
                "pinned": bool(pinned), "importance": float(importance or 0.5),
                "last_recall": float(last_recall or 0), "count": int(count or 0),
                "valid_from": float(valid_from or 0), "valid_to": float(valid_to or 0),
                "tokens": self._tokens(text), "key_tokens": self._tokens(key),
            })
        idf = self._idf(records)
        q_entities = {e["id"] for e in self._match_entities(query)}
        entity_map: dict[int, set[int]] = {}
        vec_scores: dict[int, float] = {}
        if records:
            ids = [r["id"] for r in records]
            marks = ",".join("?" * len(ids))
            with self._db() as conn:
                if q_entities:
                    for fid, eid in conn.execute(
                            f"SELECT fact_id, entity_id FROM fact_entities"
                            f" WHERE fact_id IN ({marks})", ids).fetchall():
                        entity_map.setdefault(fid, set()).add(eid)
                if query_vec is not None and np is not None:
                    try:
                        qv = np.asarray(query_vec, dtype=np.float32)
                        qn = float(np.linalg.norm(qv))
                        if qn <= 0:
                            qv = None
                        else:
                            qv = qv / qn
                    except Exception:  # noqa: BLE001
                        qv = None
                    if qv is not None:
                        for fid, dim, blob in conn.execute(
                                f"SELECT fact_id, dim, vec FROM fact_vectors"
                                f" WHERE fact_id IN ({marks})", ids).fetchall():
                            if int(dim) != int(qv.shape[0]):
                                continue
                            v = np.frombuffer(blob, dtype=np.float32)
                            if v.shape[0] != qv.shape[0]:
                                continue
                            vec_scores[fid] = float(np.dot(qv, v))
        now = time.time()
        scored = []
        for rec in records:
            rec["entity_ids"] = entity_map.get(rec["id"], set())
            if (birthday_q and "生日会" in rec["text"]
                    and not re.search(r"生日(是|在|：|:)", rec["text"])):
                continue
            rel = max(self._overlap(q, rec["tokens"], idf),
                      self._overlap(q, rec["key_tokens"], idf) * 1.10)
            sem = vec_scores.get(rec["id"], 0.0)
            if sem >= FACT_SEM_MIN_COS:
                sem_norm = min(1.0, (sem - FACT_SEM_MIN_COS) / 0.40)
                rel = max(rel, sem_norm * FACT_SEM_WEIGHT)
            if rel < FACT_MIN_REL:
                continue
            seen_at = max(rec["ts"] or 0, rec["last_recall"] or 0)
            if as_of is not None:
                fresh = 1.0
            else:
                # 访问强化：被想起越多次，衰减越慢（最多 3.8 倍半衰期）
                stability = FACT_HALF_LIFE_DAYS * (1.0 + min(rec["count"], 8) * 0.35)
                fresh = 0.5 ** (max(0.0, now - seen_at) / (stability * 86400))
            score = (rel * 0.55 + fresh * 0.20 + rec["importance"] * 0.15
                     + (0.10 if rec["pinned"] else 0.0))
            if q_entities and (rec["entity_ids"] & q_entities):
                score += ENTITY_BOOST
            rec["rel"], rec["score"], rec["sem"] = rel, score, sem
            scored.append(rec)
        scored.sort(key=lambda r: (-r["score"], -r["ts"]))
        out, used, seen_keys, seen_prefix = [], 0, set(), set()
        for rec in scored:
            if len(out) >= limit:
                break
            if len(rec["text"]) + used > max_chars:
                continue
            key = rec["key"]
            prefix = self._norm_text(rec["text"])[:12]
            if (key and key in seen_keys) or (prefix and prefix in seen_prefix):
                continue
            if key:
                seen_keys.add(key)
            if prefix:
                seen_prefix.add(prefix)
            out.append(rec)
            used += len(rec["text"])
        if touch and out and as_of is None:
            now = time.time()
            with self._db() as conn:
                conn.executemany(
                    "UPDATE facts SET last_recall_ts=?, recall_count=COALESCE(recall_count,0)+1"
                    " WHERE id=?", [(now, r["id"]) for r in out])
        return out

    def recall_facts(self, query: str = "", limit: int = FACT_INJECT_LIMIT,
                     max_chars: int = FACT_INJECT_CHARS,
                     scope: str = "owner", query_vec=None) -> list[str]:
        """按「相关度 × 鲜活度 × 重要度 × 钉住」挑事实；不相关的直接不返回。"""
        return [r["text"] for r in self._rank_facts(
            query, scope, limit, max_chars, query_vec=query_vec)]

    def search_facts(self, query: str, scope: str = "owner", limit: int = 5,
                     query_vec=None, as_of: float | None = None) -> list[dict]:
        """给 /记忆 搜索 用：带分数，方便看「为什么想起这条」。"""
        return self._rank_facts(query, scope, limit, 2000, touch=False,
                                query_vec=query_vec, as_of=as_of)

    def facts_as_of(self, as_of: float, scope: str = "owner",
                    limit: int = 12) -> list[dict]:
        """双时态：那个时刻有效的事实（包括后来被取代的旧版本）。"""
        with self._db() as conn:
            rows = conn.execute(
                "SELECT id, ts, kind, text, COALESCE(fact_key,''),"
                " COALESCE(importance,0.5), COALESCE(valid_from,0),"
                " COALESCE(valid_to,0), COALESCE(active,1)"
                " FROM facts WHERE COALESCE(valid_from,0)<=?"
                " AND (COALESCE(valid_to,0)=0 OR valid_to>?)"
                " AND (COALESCE(deleted_at,0)=0 OR deleted_at>?)"
                " AND COALESCE(kind,'chat') NOT IN ('diary','learn','self')"
                " AND text NOT LIKE ? AND (scope=? OR scope='')"
                " ORDER BY COALESCE(importance,0.5) DESC, id DESC LIMIT ?",
                (as_of, as_of, as_of, FACT_RECALL_EXCLUDE_PREFIX + "%",
                 scope, limit)).fetchall()
        return [{"id": r[0], "ts": r[1], "kind": r[2], "text": r[3], "key": r[4],
                 "importance": r[5], "valid_from": r[6], "valid_to": r[7],
                 "active": bool(r[8])} for r in rows]

    def access_stats(self, limit: int = 10) -> list[dict]:
        """访问强化：被想起最多的事实。"""
        with self._db() as conn:
            rows = conn.execute(
                "SELECT id, text, COALESCE(recall_count,0),"
                " COALESCE(last_recall_ts,0), COALESCE(importance,0.5)"
                " FROM facts WHERE COALESCE(active,1)=1"
                " AND COALESCE(deleted_at,0)=0 AND COALESCE(recall_count,0)>0"
                " ORDER BY recall_count DESC, last_recall_ts DESC LIMIT ?",
                (limit,)).fetchall()
        return [{"id": r[0], "text": r[1], "count": r[2], "last": r[3],
                 "importance": r[4]} for r in rows]

    def recent_facts(self, limit: int = FACT_INJECT_LIMIT) -> list[str]:
        """最近的长期事实（按时间，不走相关性）；lear/self 副本不进列表。"""
        with self._db() as conn:
            rows = conn.execute(
                "SELECT text FROM facts WHERE COALESCE(active,1)=1"
                " AND COALESCE(deleted_at,0)=0"
                " AND COALESCE(kind,'chat') NOT IN ('diary','learn','self')"
                " AND text NOT LIKE ?"
                " ORDER BY id DESC LIMIT ?",
                (FACT_RECALL_EXCLUDE_PREFIX + "%", limit)).fetchall()
        return [r[0] for r in rows]

    def core_facts(self, scope: str = "owner", limit: int = FACT_CORE_LIMIT) -> list[str]:
        """每次都在的「记牢的」：约定 / 高重要度事实，最多两条。"""
        with self._db() as conn:
            rows = conn.execute(
                "SELECT text FROM facts WHERE COALESCE(active,1)=1"
                " AND COALESCE(deleted_at,0)=0"
                " AND COALESCE(kind,'chat') NOT IN ('diary','learn','self')"
                " AND (COALESCE(pinned,0)=1 OR COALESCE(importance,0.5)>=0.9)"
                " AND (scope=? OR scope='')"
                " ORDER BY COALESCE(importance,0.5) DESC, ts DESC LIMIT ?",
                (scope, limit)).fetchall()
        return [r[0] for r in rows]

    def recent_events(self, limit: int = EVENT_RECENT,
                      kinds: tuple[str, ...] | None = None,
                      scope: str = "owner") -> list[str]:
        with self._db() as conn:
            if kinds:
                marks = ",".join("?" * len(kinds))
                rows = conn.execute(
                    f"SELECT text FROM events WHERE kind IN ({marks})"
                    " AND (scope=? OR scope='') ORDER BY id DESC LIMIT ?",
                    (*kinds, scope, limit)).fetchall()
            else:
                rows = conn.execute(
                    "SELECT text FROM events WHERE (scope=? OR scope='')"
                    " ORDER BY id DESC LIMIT ?", (scope, limit)).fetchall()
        return [r[0] for r in rows]

    # ---------- 日汇总：一天一条，永久 ----------
    # 原始事件只留 120 天，而"10.22 那天我干了什么"要能一直答得出来，
    # 所以每天压一条 days（正文就是那天的日记），问到日期时优先用它。

    def add_day(self, day: str, text: str, stats: dict | None = None,
                title: str = "", tags: list[str] | None = None) -> bool:
        """写或更新某一天的汇总，day 用 YYYY-MM-DD。

        title / tags 不传就自动生成（标题=正文第一句，标签=正文里出现的实体）；
        传了就用手写的——both 都会进二字组索引，供 recall_diary 关键词翻。
        """
        day = (day or "").strip()
        text = (text or "").strip()
        if not day or not text:
            return False
        text = text[:600]
        title = (title or "").strip()[:40] or self.derive_title(text)
        tag_list = [str(t).strip() for t in (tags or self._day_tags(text)) if str(t).strip()][:5]
        tag_line = "、".join(tag_list)
        grams = fts_zh.bigrams(f"{title} {tag_line} {text}") if fts_zh is not None else ""
        with self._db() as conn:
            conn.execute(
                "INSERT INTO days(day, text, stats, ts, title, tags, grams)"
                " VALUES (?,?,?,?,?,?,?)"
                " ON CONFLICT(day) DO UPDATE SET text=excluded.text,"
                " stats=excluded.stats, ts=excluded.ts, title=excluded.title,"
                " tags=excluded.tags, grams=excluded.grams",
                (day, text, json.dumps(stats or {}, ensure_ascii=False), time.time(),
                 title, tag_line, grams),
            )
        return True

    def recall_day(self, day: str) -> dict | None:
        with self._db() as conn:
            row = conn.execute(
                "SELECT day, text, stats, ts FROM days WHERE day=?", (day,)
            ).fetchone()
        if not row:
            return None
        return {"day": row[0], "text": row[1], "stats": row[2], "ts": row[3]}

    def recent_days(self, limit: int = 7) -> list[dict]:
        with self._db() as conn:
            rows = conn.execute(
                "SELECT day, text, stats FROM days ORDER BY day DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{"day": r[0], "text": r[1], "stats": r[2]} for r in rows]

    # ---------- 日记三层（P1-C）：标题常驻 / 二字组检索 / 原文按需展开 ----------
    @staticmethod
    def derive_title(text: str, limit: int = 14) -> str:
        """没给标题时取正文第一句，截到 limit 字。"""
        s = (text or "").strip().split("\n")[0]
        for sep in "。！？!?；;，,":
            i = s.find(sep)
            if i > 0:
                s = s[:i]
                break
        s = s.strip(" 　，,。.！!？?…~～")
        return (s[:limit] + "…") if len(s) > limit else s

    @staticmethod
    def _day_tags(text: str, limit: int = 3) -> list[str]:
        """正文里出现的实体名当标签（零成本、可检索、能在目录里当锚点）。"""
        hay = text or ""
        tags: list[str] = []
        for name, aliases, _typ, _summary in ENTITY_SEEDS:
            forms = [name] + [a.strip() for a in (aliases or "").split(",") if a.strip()]
            if any(len(f) >= 2 and f in hay for f in forms):
                tags.append(name)
            if len(tags) >= limit:
                break
        return tags

    def diary_index(self, limit: int = 8) -> str:
        """常驻提示词的日记目录：只放「日期 + 标题」，一篇约 8-10 token。"""
        try:
            with self._db() as conn:
                rows = conn.execute(
                    "SELECT day, title, tags FROM days ORDER BY day DESC LIMIT ?",
                    (max(0, min(int(limit), 20)),)).fetchall()
        except sqlite3.OperationalError:
            return ""
        lines = []
        for day, title, tags in rows:
            label = (title or "").strip() or (tags or "") or "（没标题）"
            lines.append(f"- {str(day)[5:]} {label}")
        return "\n".join(lines)

    def search_days(self, query: str, limit: int = 3) -> list[dict]:
        """按关键词翻日记：二字组 BM25 排序，命中不了退整串 LIKE。

        返回 [{"day","title","text","tags"}]；正文截 240 字，够模型判断要不要细看。
        """
        q = (query or "").strip()
        if not q:
            return []
        limit = max(1, min(int(limit), 10))
        rows: list[tuple] = []
        match = fts_zh.grams_query(q) if fts_zh is not None else ""
        if match:
            try:
                with self._db() as conn:
                    rows = conn.execute(
                        "SELECT d.day, d.title, d.text, d.tags FROM days_fts f"
                        " JOIN days d ON d.rowid = f.rowid"
                        " WHERE f MATCH ? ORDER BY bm25(f) LIMIT ?",
                        (match, limit)).fetchall()
            except sqlite3.OperationalError:
                rows = []
        if not rows:
            with self._db() as conn:
                rows = conn.execute(
                    "SELECT day, title, text, tags FROM days"
                    " WHERE text LIKE ? OR title LIKE ? OR tags LIKE ?"
                    " ORDER BY day DESC LIMIT ?",
                    (f"%{q}%", f"%{q}%", f"%{q}%", limit)).fetchall()
        return [{"day": r[0], "title": r[1], "text": (r[2] or "")[:240], "tags": r[3]}
                for r in rows]

    @staticmethod
    def day_stats_text(rec: dict) -> str:
        """「（看了 160 个视频，聊了 62 句）」——日记正文不写数字，这里补上。"""
        try:
            stats = json.loads(rec.get("stats") or "{}")
        except Exception:  # noqa: BLE001
            stats = {}
        bits = []
        if stats.get("videos"):
            bits.append(f"看了 {stats['videos']} 个视频")
        if stats.get("comments"):
            bits.append(f"留了 {stats['comments']} 条评论")
        if stats.get("chat"):
            bits.append(f"聊了 {stats['chat']} 句")
        return f"（{'，'.join(bits)}）" if bits else ""

    def events_of_day(self, day: str, limit: int = 4, scope: str = "owner") -> list[str]:
        """那天的几条原始事件（只留 120 天，查不到就算了）。"""
        try:
            from datetime import datetime

            start = datetime.strptime(day, "%Y-%m-%d").timestamp()
        except Exception:  # noqa: BLE001
            return []
        try:
            with self._db() as conn:
                rows = conn.execute(
                    "SELECT text FROM events WHERE ts>=? AND ts<?"
                    " AND (scope=? OR scope='') ORDER BY id LIMIT ?",
                    (start, start + 86400, scope, limit),
                ).fetchall()
            return [r[0] for r in rows]
        except Exception:  # noqa: BLE001
            return []

    @staticmethod
    def parse_day(query: str) -> str:
        """从一句话里认出她在问哪天：2026-10-22 / 10.22 / 10月22 / 昨天 / 前天 / 今天。"""
        from datetime import date, datetime, timedelta

        q = (query or "").strip()
        if not q:
            return ""
        today = date.today()
        if "前天" in q:
            return (today - timedelta(days=2)).strftime("%Y-%m-%d")
        if "昨天" in q or "昨日" in q:
            return (today - timedelta(days=1)).strftime("%Y-%m-%d")
        if "今天" in q or "今日" in q:
            return today.strftime("%Y-%m-%d")

        explicit_year = False
        m = re.search(r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", q)
        if m:
            explicit_year = True
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            m = re.search(r"(?<![\d.])(\d{1,2})\s*[-/.月,，]\s*(\d{1,2})(?![\d.])", q)
            if not m:
                return ""
            y, mo, d = today.year, int(m.group(1)), int(m.group(2))
        try:
            picked = date(y, mo, d)
        except ValueError:
            return ""
        if not explicit_year and picked > today:
            try:
                picked = picked.replace(year=y - 1)
            except ValueError:
                return ""
        return picked.strftime("%Y-%m-%d")

    def taste_profile(self, limit: int = 5) -> str:
        """读 dafeiyu_bili 维护的 prefs 表，拼成"她的口味"。"""
        try:
            with self._db() as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS prefs (topic TEXT PRIMARY KEY,"
                    " score REAL NOT NULL DEFAULT 0, updated_at REAL NOT NULL DEFAULT 0)"
                )
                prefs = {r[0]: r[1] for r in conn.execute("SELECT topic, score FROM prefs")}
        except Exception:  # noqa: BLE001
            return ""
        good = sorted([p for p in prefs.items() if p[1] > 0.3], key=lambda x: -x[1])[:limit]
        bad = sorted([p for p in prefs.items() if p[1] < -0.3], key=lambda x: x[1])[:3]
        if not good:
            # 现有打分是逐次累加的，容易把所有题材都压到 -5；没有正向样本时
            # 宁可不注入，也别告诉她「音乐 -5.0、游戏 -5.0」这种和人设打架的话。
            return ""
        parts = []
        if good:
            parts.append("喜欢：" + "、".join(f"{t}（{s:+.1f}）" for t, s in good))
        if bad:
            parts.append("不太喜欢：" + "、".join(f"{t}（{s:+.1f}）" for t, s in bad))
        return "\n".join(parts)

    # ---------- 她自己的设定（可以自己改） ----------
    SELF_KEYS = {
        "tone": "说话习惯（句子长短、语气、口头禅、标点）",
        "likes": "她喜欢的东西",
        "dislikes": "她讨厌的东西",
        "call_owner": "怎么称呼主人",
        "self_call": "怎么自称",
        "initiative": "主动程度（多黏人 / 多独立）",
        "habits": "其他习惯（比如会不会用表情、会不会反问）",
    }

    def get_self(self) -> dict[str, str]:
        with self._db() as conn:
            rows = conn.execute("SELECT key, value FROM self_profile").fetchall()
        return {r[0]: r[1] for r in rows}

    def set_self(self, key: str, value: str, reason: str = "") -> bool:
        key = (key or "").strip()
        value = (value or "").strip()[:200]
        if key not in self.SELF_KEYS or not value:
            return False
        with self._db() as conn:
            conn.execute(
                "INSERT INTO self_profile(key, value, reason, updated_at) VALUES (?,?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, "
                "reason=excluded.reason, updated_at=excluded.updated_at",
                (key, value, (reason or "")[:120], time.time()),
            )
        logger.info(f"[memory] 她改了设定 {key}={value[:40]}（{reason[:30]}）")
        return True

    def drop_self(self, key: str) -> bool:
        with self._db() as conn:
            cur = conn.execute("DELETE FROM self_profile WHERE key=?", ((key or "").strip(),))
            return cur.rowcount > 0

    def _self_block(self) -> str:
        data = self.get_self()
        if not data:
            return ""
        lines = [f"- {self.SELF_KEYS.get(k, k)}：{v}" for k, v in data.items()]
        return "【你自己定下的相处方式】（可以随着日子慢慢改，改了要照着做）\n" + "\n".join(lines)

    # ---------- 人设演进（改之前要主人点头） ----------
    PERSONA_ID = "dafeiyu"
    PERSONA_FILE = Path(__file__).resolve().parents[5] / "self" / "persona.md"
    PERSONA_MIRROR = Path(__file__).resolve().parents[5] / "self" / "persona.md"
    PERSONA_HISTORY = Path(__file__).resolve().parents[5] / "self" / "persona_history"
    # AstrBot 的主库（插件在 qq/astrbot/data/plugins/ 下，往上四级是 qq）
    DATA_DB = Path(__file__).resolve().parents[4] / "astrbot" / "data" / "data_v4.db"

    def read_persona(self) -> str:
        db = self.DATA_DB
        try:
            with closing(sqlite3.connect(db, timeout=10)) as conn:
                row = conn.execute(
                    "SELECT system_prompt FROM personas WHERE persona_id=?",
                    (self.PERSONA_ID,)).fetchone()
            if row and row[0]:
                return row[0]
        except Exception:  # noqa: BLE001
            pass
        try:
            return self.PERSONA_FILE.read_text(encoding="utf-8")
        except Exception:  # noqa: BLE001
            return ""

    def write_persona(self, text: str) -> bool:
        text = (text or "").strip()
        if len(text) < 200:
            return False
        db = self.DATA_DB
        try:
            self.PERSONA_HISTORY.mkdir(parents=True, exist_ok=True)
            (self.PERSONA_HISTORY / f"{time.strftime('%Y%m%d-%H%M%S')}.txt").write_text(
                text, encoding="utf-8")
            self.PERSONA_FILE.write_text(text, encoding="utf-8")
            self.sync_persona_mirror(text)
            with closing(sqlite3.connect(db, timeout=10)) as conn:
                conn.execute(
                    "UPDATE personas SET system_prompt=?, updated_at=? WHERE persona_id=?",
                    (text, time.strftime("%Y-%m-%d %H:%M:%S"), self.PERSONA_ID))
                conn.commit()
            logger.info(f"[memory] 人设已更新（{len(text)} 字）")
            return True
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[memory] 写人设失败: {exc}")
            return False

    def sync_persona_mirror(self, text: str) -> bool:
        """把 bili/ 那份人设同步成同一内容（如果是硬链接则本来就已经同步）。"""
        try:
            self.PERSONA_MIRROR.parent.mkdir(parents=True, exist_ok=True)
            if self.PERSONA_MIRROR.exists():
                try:
                    if os.path.samefile(self.PERSONA_MIRROR, self.PERSONA_FILE):
                        return True  # 硬链接：写主文件就等于写它
                except OSError:
                    pass
            self.PERSONA_MIRROR.write_text(text, encoding="utf-8")
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 同步 bili 人设副本失败: {exc}")
            return False

    def add_proposal(self, original: str, proposed: str, reason: str) -> int:
        with self._db() as conn:
            cur = conn.execute(
                "INSERT INTO persona_proposals(ts, original, proposed, reason) VALUES (?,?,?,?)",
                (time.time(), original[:300], proposed[:300], reason[:160]))
            return int(cur.lastrowid)

    def list_proposals(self) -> list[dict]:
        with self._db() as conn:
            rows = conn.execute(
                "SELECT id, original, proposed, reason FROM persona_proposals"
                " WHERE status='wait' ORDER BY id").fetchall()
        return [{"id": r[0], "original": r[1], "proposed": r[2], "reason": r[3]} for r in rows]

    def set_proposal(self, pid: int, status: str) -> bool:
        with self._db() as conn:
            cur = conn.execute(
                "UPDATE persona_proposals SET status=? WHERE id=? AND status='wait'",
                (status, pid))
            return cur.rowcount > 0

    def apply_proposal(self, pid: int) -> tuple[bool, str]:
        """把一条提案落到人设里（替换原文那句话）。"""
        with self._db() as conn:
            row = conn.execute(
                "SELECT original, proposed FROM persona_proposals WHERE id=? AND status='wait'",
                (pid,)).fetchone()
        if not row:
            return False, "没有这条待审提案"
        original, proposed = row[0].strip(), row[1].strip()
        text = self.read_persona()
        if not text:
            return False, "读不到当前人设"
        if original and original in text:
            new_text = text.replace(original, proposed, 1)
        else:
            new_text = text.rstrip() + "\n- " + proposed
        if not self.write_persona(new_text):
            return False, "写人设失败"
        self.set_proposal(pid, "approved")
        self.add_event("self", f"我改了自己的设定：{original[:40]} → {proposed[:40]}")
        return True, proposed

    async def propose_persona(self) -> int:
        """让模型看一遍人设 + 最近的记忆，提 1 条具体修改建议。"""
        provider = self.context.get_using_provider()
        if not provider:
            return 0
        text = await asyncio.to_thread(self.read_persona)
        if not text:
            return 0
        facts = await asyncio.to_thread(self.recent_facts, 20)
        diary = await asyncio.to_thread(self.recent_events, 10, ("self", "bili"))
        profile = await asyncio.to_thread(self.get_self)
        prompt = (
            "这是你当前的人设：\n---\n" + text[:2200] + "\n---\n\n"
            "你最近记得的事：\n" + "\n".join(facts[-12:]) + "\n\n"
            "最近发生：\n" + "\n".join(diary[-6:]) + "\n\n"
            "你自己定下的：\n" + ("\n".join(f"- {k}: {v}" for k, v in profile.items()) or "（还没定）")
            + "\n\n你觉得人设里哪一句已经不太像现在的你了？挑一句，改成更贴近你的说法。\n"
            "只在真的有感觉时才改，不要为了改而改。\n"
            "严格输出三行：\n原文：<人设里原封不动的一句，10-40 字>\n改成：<同位置替换后的句子>\n理由：<一句话>"
        )
        try:
            resp = await provider.text_chat(
                prompt=prompt,
                system_prompt="你是「大肥鱼」，正在读自己的人设，想让它更像现在的自己。诚实、克制。",
            )
            if ledger is not None:
                ledger.record_usage("persona", resp)
            raw = (resp.completion_text or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 生成人设提案失败: {exc}")
            return 0
        m1 = re.search(r"原文[:：]\s*(.+)", raw)
        m2 = re.search(r"改成[:：]\s*(.+)", raw)
        m3 = re.search(r"理由[:：]\s*(.+)", raw)
        if not (m1 and m2):
            logger.info("[memory] 这次没有值得改的地方")
            return 0
        original, proposed = m1.group(1).strip(), m2.group(1).strip()
        if original == proposed or len(original) < 4 or len(proposed) < 4:
            return 0
        if original not in text:
            logger.info(f"[memory] 提案原文在人设里找不到：{original[:30]}")
            return 0
        pid = await asyncio.to_thread(self.add_proposal, original, proposed,
                                       (m3.group(1).strip() if m3 else ""))
        logger.info(f"[memory] 人设提案 #{pid}：{original[:20]} → {proposed[:20]}")
        return pid

    async def _persona_loop(self) -> None:
        await asyncio.sleep(600)
        while True:
            try:
                await asyncio.sleep(3600)
                hour = int(time.strftime("%H"))
                if hour < int(self.config.get("persona_hour", 22)):
                    continue
                # 两次提案至少隔 20 小时（配置存不住，用内存时间戳）
                if time.time() - getattr(self, "_last_persona_ts", 0) < 20 * 3600:
                    continue
                pid = await self.propose_persona()
                if pid:
                    self._last_persona_ts = time.time()
                    item = next((x for x in self.list_proposals() if x["id"] == pid), None)
                    detail = (f"  原来：{item['original'][:40]}\n  改成：{item['proposed'][:40]}\n"
                              f"  因为：{item['reason'][:40]}" if item else "")
                    await self._say(f"我今天想了想自己，想改一句人设（#{pid}）：\n{detail}\n"
                                    f"/同意 {pid} 改，/驳回 {pid} 不改，/待审人设 看全部")
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[memory] 人设提案循环异常: {exc}")

    # ---------- 知识（刷B站学到的） ----------
    def _ensure_knowledge_cols(self, conn: sqlite3.Connection) -> None:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(knowledge)")}
        for col, ddl in (
            ("active", "ALTER TABLE knowledge ADD COLUMN active INTEGER NOT NULL DEFAULT 1"),
            ("superseded_by", "ALTER TABLE knowledge ADD COLUMN superseded_by INTEGER NOT NULL DEFAULT 0"),
            ("superseded_at", "ALTER TABLE knowledge ADD COLUMN superseded_at REAL NOT NULL DEFAULT 0"),
        ):
            if col not in cols:
                conn.execute(ddl)

    def recent_knowledge(self, limit: int = 8, topic: str = "", include_old: bool = False) -> list[dict]:
        cond = "" if include_old else " WHERE active=1"
        with self._db() as conn:
            self._ensure_knowledge_cols(conn)
            if topic:
                cond += (" AND " if cond else " WHERE ") + "topic LIKE ?"
                rows = conn.execute(
                    "SELECT id, topic, points, usage, title, active, superseded_by FROM knowledge"
                    + cond + " ORDER BY id DESC LIMIT ?", (f"%{topic}%", limit)).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, topic, points, usage, title, active, superseded_by FROM knowledge"
                    + cond + " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": r[0], "topic": r[1], "points": r[2], "usage": r[3], "title": r[4],
                 "active": bool(r[5]), "superseded_by": r[6]} for r in rows]

    def correct_knowledge(self, kid: int, new_points: str) -> int:
        """纠正一条知识：旧的那条标记被取代，新的作为修订版插进来（留痕）。"""
        with self._db() as conn:
            self._ensure_knowledge_cols(conn)
            old = conn.execute(
                "SELECT bvid, title, owner, topic, usage, stage FROM knowledge WHERE id=?",
                (kid,)).fetchone()
            if not old:
                return 0
            cur = conn.execute(
                "INSERT INTO knowledge(ts, bvid, title, owner, topic, points, usage,"
                " stage, next_review_ts, active) VALUES (?,?,?,?,?,?,?,?,?,1)",
                (time.time(), old[0], old[1], old[2], old[3], new_points[:300], old[4],
                 old[5] or 0, time.time() + 86400))
            new_id = int(cur.lastrowid)
            conn.execute(
                "UPDATE knowledge SET active=0, superseded_by=?, superseded_at=? WHERE id=?",
                (new_id, time.time(), kid))
        return new_id

    def drop_knowledge(self, kid: int) -> bool:
        with self._db() as conn:
            cur = conn.execute("DELETE FROM knowledge WHERE id=?", (kid,))
            return cur.rowcount > 0

    def knowledge_history(self, topic: str = "", limit: int = 10) -> list[dict]:
        with self._db() as conn:
            self._ensure_knowledge_cols(conn)
            if topic:
                rows = conn.execute(
                    "SELECT id, topic, points, active, ts FROM knowledge WHERE topic LIKE ?"
                    " ORDER BY id DESC LIMIT ?", (f"%{topic}%", limit)).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, topic, points, active, ts FROM knowledge"
                    " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": r[0], "topic": r[1], "points": r[2], "active": bool(r[3]), "ts": r[4]}
                for r in rows]

    def search_knowledge(self, query: str, limit: int = 3) -> list[dict]:
        """按关键词从知识库里捞几条（聊到相关话题时提醒她"你学过"）。"""
        import re as _re

        q = (query or "").strip()
        words: list[str] = []
        # 中文用 2 字滑窗（"六路看懂" → 六路/路看/看懂），英文按词
        for seg in _re.findall(r"[\u4e00-\u9fa5]{2,}", q):
            words += [seg[i:i + 2] for i in range(len(seg) - 1)][:6]
        words += _re.findall(r"[A-Za-z0-9]{2,}", q)[:4]
        words = list(dict.fromkeys(w for w in words if len(w) >= 2))
        words = [w for w in words if w not in KNOW_STOP_WORDS][:10]
        if not words:
            return []
        where = " OR ".join(["topic LIKE ? OR points LIKE ? OR title LIKE ?"] * len(words))
        params: list[str] = []
        for w in words:
            params += [f"%{w}%"] * 3
        with self._db() as conn:
            rows = conn.execute(
                f"SELECT topic, points, usage, title, ts FROM knowledge"
                f" WHERE ({where}) AND COALESCE(active,1)=1"
                " ORDER BY id DESC LIMIT 40", (*params,)).fetchall()
        # 只保留「真的聊到了」的：泛词已被过滤，命中太少的直接不要
        scored = []
        for r in rows:
            hay = f"{r[0] or ''}{r[1] or ''}{r[3] or ''}"
            matched = [w for w in words if w in hay]
            if not matched:
                continue
            long_hit = any(len(w) >= 3 for w in matched)
            if len(matched) < 2 and not long_hit:
                continue
            hit = len(matched) / max(1, min(len(words), 4))
            if hit < (0.25 if long_hit else 0.5):
                continue
            scored.append((hit * 0.7 + self._freshness(r[4] or 0, KNOW_HALF_LIFE_DAYS) * 0.3, r))
        scored.sort(key=lambda x: -x[0])
        return [{"topic": r[1][0], "points": r[1][1], "usage": r[1][2], "title": r[1][3]}
                for r in scored[:limit]]

    # ---------- 间隔复习：1 / 3 / 7 / 30 天 ----------
    REVIEW_DAYS = [1, 3, 7, 30]
    REVIEW_HOURS = (9, 23)      # 只在这个时间段提醒
    REVIEW_MAX_PER_DAY = 2

    def due_knowledge(self, limit: int = 3) -> list[dict]:
        now = time.time()
        with self._db() as conn:
            rows = conn.execute(
                "SELECT id, topic, points, usage, title, stage FROM knowledge"
                " WHERE next_review_ts > 0 AND next_review_ts <= ?"
                " ORDER BY next_review_ts LIMIT ?", (now, limit)).fetchall()
        return [{"id": r[0], "topic": r[1], "points": r[2], "usage": r[3],
                 "title": r[4], "stage": r[5]} for r in rows]

    def mark_reviewed(self, kid: int) -> int:
        """复习完把 stage 往前推，按 1/3/7/30 天排下一次。"""
        with self._db() as conn:
            row = conn.execute("SELECT stage FROM knowledge WHERE id=?", (kid,)).fetchone()
            if not row:
                return -1
            stage = int(row[0] or 0) + 1
            idx = min(stage, len(self.REVIEW_DAYS) - 1)
            nxt = time.time() + self.REVIEW_DAYS[idx] * 86400
            conn.execute("UPDATE knowledge SET stage=?, next_review_ts=? WHERE id=?",
                         (stage, nxt, kid))
        return stage

    def review_plan(self, limit: int = 6) -> list[dict]:
        with self._db() as conn:
            rows = conn.execute(
                "SELECT topic, points, stage, next_review_ts FROM knowledge"
                " ORDER BY next_review_ts LIMIT ?", (limit,)).fetchall()
        return [{"topic": r[0], "points": r[1], "stage": r[2], "at": r[3]} for r in rows]

    def _review_text(self, item: dict) -> str:
        part = item["points"][:70]
        if item.get("usage"):
            return f"翻到之前学的一条：{part}\n（当时记的用处：{item['usage'][:40]}）"
        return f"翻到之前学的一条：{part}"

    async def _review_loop(self) -> None:
        await asyncio.sleep(240)
        while True:
            try:
                await asyncio.sleep(1800)
                hour = int(time.strftime("%H"))
                lo, hi = self.REVIEW_HOURS
                if not (lo <= hour < hi):
                    continue
                if self._reviews_today >= self.REVIEW_MAX_PER_DAY:
                    continue
                items = await asyncio.to_thread(self.due_knowledge, 1)
                if not items:
                    continue
                item = items[0]
                # 复习只记日志，不发 QQ（主人明确要求静默）
                logger.info(f"[memory] 复习：{self._review_text(item)[:60]}")
                await asyncio.to_thread(self.mark_reviewed, item["id"])
                self._reviews_today += 1
                logger.info(f"[memory] 复习了一条：{item['points'][:30]}")
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[memory] 复习失败: {exc}")

    async def _say(self, text: str) -> None:
        from astrbot.api.event import MessageChain
        from astrbot.api.message_components import Plain

        umo = self.config.get("target") or "qq-napcat:FriendMessage:2868452967"
        try:
            await self.context.send_message(umo, MessageChain([Plain(text)]))
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 发送失败: {exc}")

    # ---------- P1 00:00 的梦：把一天压成几句叙事 ----------
    def recent_narratives(self, limit: int = 3) -> list[dict]:
        with self._db() as conn:
            rows = conn.execute(
                "SELECT day, text, kind, importance FROM narratives"
                " WHERE kind IN ('day', 'milestone')"
                " ORDER BY day DESC, id DESC LIMIT ?", (limit,)).fetchall()
        return [{"day": r[0], "text": r[1], "kind": r[2], "importance": r[3]}
                for r in rows]

    @staticmethod
    def _parse_dream(raw: str) -> tuple[list[dict], list[dict]]:
        text = (raw or "").strip()
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            try:
                data = json.loads(text[start:end + 1])
            except Exception:  # noqa: BLE001
                data = None
            if isinstance(data, dict):
                narratives = []
                for row in data.get("narratives") or []:
                    if not isinstance(row, dict):
                        continue
                    body = str(row.get("text") or "").strip()
                    if not (4 <= len(body) <= 80):
                        continue
                    try:
                        importance = max(0.0, min(1.0, float(row.get("importance", 0.6))))
                    except (TypeError, ValueError):
                        importance = 0.6
                    narratives.append({
                        "text": body, "importance": importance,
                        "kind": "milestone" if row.get("milestone") else "day",
                    })
                entities = []
                for row in data.get("entities") or []:
                    if not isinstance(row, dict):
                        continue
                    name = str(row.get("name") or "").strip()[:20]
                    summary = str(row.get("summary") or "").strip()[:120]
                    if name and summary:
                        entities.append({"name": name, "summary": summary})
                if narratives:
                    return narratives[:DREAM_MAX_NARRATIVES], entities[:6]
        # 兜底：一行一条叙事
        lines = [re.sub(r"^[\-\d.、\s]+", "", x).strip().strip("，,。")
                 for x in text.splitlines()]
        lines = [x for x in lines if 4 <= len(x) <= 80]
        return ([{"text": x, "importance": 0.55, "kind": "day"} for x in lines[:3]], [])

    async def _dream_once(self, day: str = "", force: bool = False) -> int:
        if self._dreaming:
            return 0
        from datetime import date, datetime, timedelta

        target = (day or (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")).strip()
        try:
            start = datetime.strptime(target, "%Y-%m-%d").timestamp()
        except Exception:  # noqa: BLE001
            return 0
        end = start + 86400
        with self._db() as conn:
            if not force:
                row = conn.execute("SELECT status FROM dream_runs WHERE day=?",
                                   (target,)).fetchone()
                if row:
                    return 0
            facts = [r[0] for r in conn.execute(
                "SELECT text FROM facts WHERE ts>=? AND ts<? AND COALESCE(active,1)=1"
                " AND COALESCE(kind,'chat') NOT IN ('diary','learn','self')"
                " ORDER BY id LIMIT 20", (start, end)).fetchall()]
            entities = [f"{r[0]}：{r[1]}" for r in conn.execute(
                "SELECT name, summary FROM entities WHERE summary<>'' LIMIT 12").fetchall()]
        day_rec = self.recall_day(target)
        events = self.events_of_day(target, 30, "owner")
        if not day_rec and not events and not facts:
            with self._db() as conn:
                conn.execute("INSERT OR REPLACE INTO dream_runs(day, ts, status)"
                             " VALUES (?,?, 'empty')", (target, time.time()))
            return 0
        provider = self.context.get_using_provider()
        if not provider:
            return 0
        context = [
            f"昨天：{target}",
            "日记：" + ((day_rec or {}).get("text") or "（没写）")[:600],
            "发生的事：" + ("；".join(events[:20]) or "（没什么）"),
            "那天新记的事：" + ("；".join(facts) or "（没有）"),
            "你已有的实体卡：" + ("；".join(entities) or "（还没有）"),
        ]
        self._dreaming = True
        try:
            resp = await provider.text_chat(
                prompt="\n".join(context) + "\n\n按 system 的格式输出 JSON。",
                system_prompt=DREAM_SYSTEM)
            if ledger is not None:
                ledger.record_usage("dream", resp)
            narratives, ent_updates = self._parse_dream(
                (resp.completion_text or "").strip())
            if not narratives:
                logger.info(f"[memory] 梦 {target}：没提炼出叙事")
                with self._db() as conn:
                    conn.execute("INSERT OR REPLACE INTO dream_runs(day, ts, status)"
                                 " VALUES (?,?, 'empty')", (target, time.time()))
                return 0
            with self._db() as conn:
                if force:
                    conn.execute("DELETE FROM narratives WHERE day=?", (target,))
                conn.executemany(
                    "INSERT INTO narratives(day, kind, text, importance, ts)"
                    " VALUES (?,?,?,?,?)",
                    [(target, n["kind"], n["text"], n["importance"], time.time())
                     for n in narratives])
                now = time.time()
                for ent in ent_updates:
                    conn.execute(
                        "UPDATE entities SET summary=?, updated_at=? WHERE name=?",
                        (ent["summary"], now, ent["name"]))
                conn.execute("INSERT OR REPLACE INTO dream_runs(day, ts, status)"
                             " VALUES (?,?, 'done')", (target, now))
            logger.info(f"[memory] 梦 {target}：{len(narratives)} 条叙事，"
                        f"{len(ent_updates)} 张实体卡")
            return len(narratives)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 做梦失败 {target}: {exc}")
            return 0
        finally:
            self._dreaming = False

    async def _dream_loop(self) -> None:
        await asyncio.sleep(90)
        while True:
            try:
                now = time.localtime()
                if now.tm_hour >= 1 or (now.tm_hour == 0 and now.tm_min >= 30):
                    await self._dream_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[memory] 梦循环异常: {exc}")
            await asyncio.sleep(1800)

    # ---------- P2 管理页 / 图谱 API ----------
    def _register_web_apis(self) -> None:
        routes = (
            ("dashboard", self._api_dashboard, ["GET"], "记忆面板数据"),
            ("search", self._api_search, ["GET"], "搜索记忆"),
            ("graph", self._api_graph, ["GET"], "实体关系图"),
            ("fact/delete", self._api_fact_delete, ["POST"], "软删除事实"),
            ("fact/restore", self._api_fact_restore, ["POST"], "恢复事实"),
            ("entity/summary", self._api_entity_summary, ["POST"], "更新实体摘要"),
            ("dream/run", self._api_dream_run, ["POST"], "手动做梦"),
        )
        for route, handler, methods, desc in routes:
            try:
                self.context.register_web_api(
                    f"/dafeiyu_memory/{route}", handler, methods, desc)
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"[memory] 注册 Web API {route} 失败: {exc}")

    async def _api_dashboard(self):
        from quart import jsonify

        with self._db() as conn:
            def one(sql: str, *args):
                row = conn.execute(sql, args).fetchone()
                return int(row[0]) if row and row[0] is not None else 0

            stats = {
                "version": conn.execute("PRAGMA user_version").fetchone()[0],
                "facts": one("SELECT COUNT(*) FROM facts WHERE COALESCE(active,1)=1"
                             " AND COALESCE(deleted_at,0)=0"),
                "deleted": one("SELECT COUNT(*) FROM facts WHERE COALESCE(deleted_at,0)>0"),
                "entities": one("SELECT COUNT(*) FROM entities"),
                "links": one("SELECT COUNT(*) FROM fact_entities"),
                "narratives": one("SELECT COUNT(*) FROM narratives"),
                "vectors": one("SELECT COUNT(*) FROM fact_vectors"),
                "dreams": one("SELECT COUNT(*) FROM dream_runs WHERE status='done'"),
            }
            facts = [{
                "id": r[0], "ts": r[1], "kind": r[2], "text": r[3],
                "key": r[4], "importance": r[5], "scope": r[6],
                "count": r[7], "last": r[8], "active": bool(r[9]),
                "deleted": r[10] > 0,
                "ts_text": time.strftime("%m-%d %H:%M", time.localtime(r[1] or 0)),
            } for r in conn.execute(
                "SELECT id, ts, kind, text, COALESCE(fact_key,''),"
                " COALESCE(importance,0.5), COALESCE(scope,'owner'),"
                " COALESCE(recall_count,0), COALESCE(last_recall_ts,0),"
                " COALESCE(active,1), COALESCE(deleted_at,0)"
                " FROM facts WHERE COALESCE(kind,'chat') NOT IN ('diary','learn','self')"
                " ORDER BY id DESC LIMIT 60").fetchall()]
            entities = [{
                "id": r[0], "name": r[1], "type": r[2], "aliases": r[3],
                "summary": r[4] or "", "last_seen": r[5],
            } for r in conn.execute(
                "SELECT id, name, type, aliases, summary, last_seen"
                " FROM entities ORDER BY id").fetchall()]
            narratives = [{
                "day": r[0], "kind": r[1], "text": r[2], "importance": r[3],
            } for r in conn.execute(
                "SELECT day, kind, text, importance FROM narratives"
                " ORDER BY day DESC, id DESC LIMIT 30").fetchall()]
        return jsonify({"stats": stats, "facts": facts,
                        "entities": entities, "narratives": narratives})

    async def _api_search(self):
        from quart import jsonify, request

        q = (request.args.get("q") or "").strip()
        if not q:
            return jsonify({"hits": []})
        qvec = None
        if self.config.get("semantic_memory", True):
            try:
                qvec = await asyncio.wait_for(self._query_embedding(q), timeout=2.0)
            except Exception:  # noqa: BLE001
                qvec = None
        hits = await asyncio.to_thread(self.search_facts, q, "owner", 20, qvec)
        return jsonify({"hits": [{
            "id": r["id"], "text": r["text"], "score": round(r["score"], 3),
            "rel": round(r["rel"], 3), "sem": round(r.get("sem", 0.0), 3),
            "kind": r["kind"], "key": r["key"],
        } for r in hits]})

    async def _api_graph(self):
        from quart import jsonify

        return jsonify(await asyncio.to_thread(self.graph_data, 100))

    async def _api_fact_delete(self):
        from quart import jsonify, request

        data = await request.get_json() or {}
        try:
            fid = int(data.get("id") or 0)
        except (TypeError, ValueError):
            fid = 0
        ok = self.forget_fact(fid, str(data.get("scope") or "owner")) if fid else False
        return jsonify({"ok": ok})

    async def _api_fact_restore(self):
        from quart import jsonify, request

        data = await request.get_json() or {}
        try:
            fid = int(data.get("id") or 0)
        except (TypeError, ValueError):
            fid = 0
        ok = self.restore_fact(fid, str(data.get("scope") or "owner")) if fid else False
        return jsonify({"ok": ok})

    async def _api_entity_summary(self):
        from quart import jsonify, request

        data = await request.get_json() or {}
        name = str(data.get("name") or "").strip()
        summary = str(data.get("summary") or "").strip()[:200]
        if not name:
            return jsonify({"ok": False})
        with self._db() as conn:
            cur = conn.execute(
                "UPDATE entities SET summary=?, updated_at=? WHERE name=?",
                (summary, time.time(), name))
            return jsonify({"ok": cur.rowcount > 0})

    async def _api_dream_run(self):
        from quart import jsonify, request

        data = await request.get_json() or {}
        day = str(data.get("day") or "").strip()
        n = await self._dream_once(day, force=True)
        return jsonify({"ok": bool(n), "narratives": n})

    @filter.on_astrbot_loaded()
    async def _start_review(self) -> None:
        self._reviews_today = 0
        self._review_date = time.strftime("%Y-%m-%d")
        asyncio.create_task(self._review_loop())
        # 人设演进：每天一次，先提案，等主人同意才改
        if self.config.get("persona_evolve", True):
            asyncio.create_task(self._persona_loop())
            logger.info("[memory] 人设演进已启动，%s 点后提一次建议",
                        self.config.get("persona_hour", 22))
        if self.config.get("semantic_memory", True):
            asyncio.create_task(self._embedding_loop())
            logger.info("[memory] 语义索引已启动（没配 Embedding Provider 会自动跳过）")
        if self.config.get("dream_enabled", True):
            asyncio.create_task(self._dream_loop())
            logger.info("[memory] 00:00 梦已启动")

    # ---------- 注入 ----------
    def _scope_of(self, event: AstrMessageEvent) -> str:
        """私聊主人 = owner；群 = group:<id>；陌生人私聊 = user:<id>。"""
        try:
            gid = (event.get_group_id() or "").strip()
            if gid:
                return f"group:{gid}"[:40]
            sid = (event.get_sender_id() or "").strip()
            owner = str(self.config.get("owner_id", DEFAULT_OWNER_ID)).strip()
            if sid and owner and sid != owner:
                return f"user:{sid}"[:40]
        except Exception:  # noqa: BLE001
            pass
        return "owner"

    @filter.on_llm_request()
    async def inject_memory(self, event: AstrMessageEvent, req) -> None:
        query = event.message_str or ""
        scope = self._scope_of(event)
        # 问到某一天（"10.22 你干了什么""昨天呢"）就把那天的汇总顶到最前面；
        # 日汇总里有私下的事，群里不注入。
        day = self.parse_day(query) if scope == "owner" else ""
        day_rec = await asyncio.to_thread(self.recall_day, day) if day else None
        day_events = (await asyncio.to_thread(self.events_of_day, day, 3, scope)
                      if day_rec else [])
        qvec = None
        if (scope == "owner" and self.config.get("semantic_memory", True)
                and not re.search(r"(昨天|昨晚|今天|前天)", query)):
            try:
                qvec = await asyncio.wait_for(self._query_embedding(query), timeout=2.0)
            except Exception:  # noqa: BLE001
                qvec = None
        facts = await asyncio.to_thread(self.recall_facts, query, FACT_INJECT_LIMIT,
                                        FACT_INJECT_CHARS, scope, qvec)
        core = await asyncio.to_thread(self.core_facts, scope)
        core = [c for c in core if c not in facts]
        entities = (await asyncio.to_thread(self.entity_context, query, 2)
                    if scope == "owner" else [])
        narratives = (await asyncio.to_thread(self.recent_narratives, 3)
                      if scope == "owner" else [])
        events = await asyncio.to_thread(
            self.recent_events, EVENT_RECENT, ("chat", "bili", "self"), scope)
        taste = await asyncio.to_thread(self.taste_profile)
        self_block = await asyncio.to_thread(self._self_block)
        learned = await asyncio.to_thread(self.search_knowledge, query, 3)
        mood_line = ""
        try:
            mood_line = await asyncio.to_thread(self._mood_hint)
        except Exception:  # noqa: BLE001
            pass
        # 日记目录：只有日期 + 标题（约 80 token），模型看到才想得起来去翻
        diary_idx = (await asyncio.to_thread(self.diary_index, 8)
                     if scope == "owner" else "")
        if not (facts or core or events or taste or self_block or learned
                or entities or narratives or mood_line or day_rec or diary_idx):
            return
        block = []
        if day_rec:
            line = f"【{day} 那天】{day_rec['text']}{self.day_stats_text(day_rec)}"
            if day_events:
                line += "\n" + "\n".join(f"  · {e[:60]}" for e in day_events)
            block.append(line)
        if mood_line:
            block.append(mood_line)
        if self_block:
            block.append(self_block)
        if narratives:
            block.append("【我们的故事】")
            block += [f"- {n['day'][5:]} {n['text']}" for n in narratives]
        if taste:
            block.append("【你自己的口味】")
            block += [f"- {line}" for line in taste.splitlines()]
        if learned:
            block.append("【你刷B站学过的（跟这句相关）】")
            block += [f"- [{k['topic']}] {k['points'][:60]}（{k['usage'][:30]}）" for k in learned]
        if entities:
            block.append("【关于他们】")
            block += [f"- {e['name']}：{e['summary'][:90]}" for e in entities]
        if core:
            block.append("【你记牢的】")
            block += [f"- {c}" for c in core]
        if facts:
            block.append("【你记得的事】（跨对话保留，不一定全是今天说的）")
            block += [f"- {f}" for f in facts]
        if events:
            block.append("【最近发生过】")
            block += [f"- {e}" for e in reversed(events)]
        if diary_idx:
            block.append("【你写过的日记】（想细看就调 recall_diary，按关键词或日期）")
            block.append(diary_idx)
        text = "\n".join(block)
        mode = str(self.config.get("injection_mode") or INJECTION_MODE_DEFAULT).lower()
        if mode == "system" or TextPart is None:
            self._inject_into_system(req, text)
        else:
            self._inject_as_temp_part(req, text)

    # ---------- 注入的两条路 ----------
    @staticmethod
    def _inject_as_temp_part(req, text: str) -> None:
        """把记忆块挂到本轮用户消息后面（只对本轮可见，不落会话历史）。

        为什么不写 system prompt：system 是消息数组第一条，只要它变了，
        它后面的人设、历史全部失去前缀缓存，等于每轮按全价重买一遍。
        挂在用户消息尾部时，system + 历史保持逐字不变，缓存能一直命中。
        """
        parts = getattr(req, "extra_user_content_parts", None)
        if parts is None:            # 万一 AstrBot 老版本没有这个字段
            Memory._inject_into_system(req, text)
            return
        # 工具循环/重试会多次触发 on_llm_request：按 req 去重，不要按 event 去重
        if any(isinstance(p, TextPart) and MEMORY_TAG in (getattr(p, "text", "") or "")
               for p in parts):
            return
        parts.append(TextPart(text=f"{MEMORY_TAG}\n{text}").mark_as_temp())

    @staticmethod
    def _inject_into_system(req, text: str) -> None:
        """老做法：拼进 system prompt 尾部（保留 marker，重试时不会叠两份）。"""
        base = req.system_prompt or ""
        base = re.sub(r"\n*<!-- dafeiyu-memory:start -->.*?<!-- dafeiyu-memory:end -->\n*",
                      "\n", base, flags=re.S)
        req.system_prompt = (
            f"{base}\n\n<!-- dafeiyu-memory:start -->\n"
            + text
            + "\n<!-- dafeiyu-memory:end -->")

    # ---------- 记录 ----------
    @filter.event_message_type(filter.EventMessageType.ALL)
    async def record(self, event: AstrMessageEvent) -> None:
        try:
            text = (event.message_str or "").strip()
            if not text or text.startswith("/"):
                return
            scope = self._scope_of(event)
            speaker = (event.get_sender_id() or "")[:40]
            if scope == "owner":
                prefix = "对方说"
            else:
                name = (event.get_sender_name() or "").strip()
                prefix = f"{name or '群友'}说"
            await asyncio.to_thread(self.add_event, "chat",
                                    f"{prefix}：{text[:200]}", scope, speaker)
            self._pending_msgs += 1
            if self._pending_msgs >= SUMMARIZE_EVERY:
                self._pending_msgs = 0
                if self._task is None or self._task.done():
                    self._task = asyncio.create_task(self._summarize())
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 记录失败: {exc}")

    @filter.on_llm_response()
    async def remember_reply(self, event: AstrMessageEvent, resp) -> None:
        """把她自己说过的话也记下来——不然她只记得对方，不记得自己答应过什么。"""
        try:
            reply = (getattr(resp, "completion_text", "") or "").strip()
            if not reply:
                return
            scope = self._scope_of(event)
            await asyncio.to_thread(self.add_event, "chat_self",
                                    f"我说：{reply[:300]}", scope, "self")
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 记录回复失败: {exc}")

    @staticmethod
    def _salvage_objects(text: str) -> list[dict]:
        """从被截断的 JSON 里捞回已完整的对象（括号配平，字符串内的括号不算）。

        模型输出撞 max_tokens 被截断时，最后一条往往是半截的；整批判失败会白烧
        一次调用，捞回前面完整的几条更划算。
        """
        objs: list[dict] = []
        depth, start = 0, -1
        in_str = esc = False
        for i, ch in enumerate(text or ""):
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                if depth == 0:
                    start = i
                depth += 1
            elif ch == "}" and depth > 0:
                depth -= 1
                if depth == 0 and start >= 0:
                    try:
                        obj = json.loads(text[start:i + 1])
                        if isinstance(obj, dict):
                            objs.append(obj)
                    except Exception:  # noqa: BLE001
                        pass
                    start = -1
        return objs

    @classmethod
    def _parse_summary(cls, raw: str) -> list[dict] | None:
        """解析提炼结果。

        - 返回 None = 协议失败（像 JSON 但坏了）→ 调用方保留批次、退避重试
        - 返回 []   = 合法但没有可记的 → 调用方正常收尾
          （把「空」当失败的话，纯寒暄攒的批次永远压不掉，每次触发都白烧一次调用）
        """
        text = (raw or "").strip()
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
        if not text:
            return None

        data = None
        start, end = text.find("["), text.rfind("]")
        if start >= 0 and end > start:
            try:
                data = json.loads(text[start:end + 1])
            except Exception:  # noqa: BLE001
                data = None
        if data is None:
            salvaged = cls._salvage_objects(text)     # 截断容错
            if salvaged:
                data = salvaged
        if data is not None:
            if isinstance(data, dict):
                data = [data]
            if not isinstance(data, list):
                return None
            items = []
            for row in data:
                if not isinstance(row, dict):
                    continue
                body = str(row.get("text") or row.get("content") or "").strip()
                if not (4 <= len(body) <= 80):
                    continue
                try:
                    importance = max(0.0, min(1.0, float(row.get("importance", 0.6))))
                    confidence = max(0.0, min(1.0, float(row.get("confidence", 0.8))))
                except (TypeError, ValueError):
                    importance, confidence = 0.6, 0.8
                items.append({
                    "key": str(row.get("key") or "").strip()[:40],
                    "text": body,
                    "importance": importance,
                    "confidence": confidence,
                    "about": "我们" if str(row.get("about") or "") == "我们" else "他",
                })
            return items[:6]

        if "[" in text or "{" in text:
            return None                      # 像 JSON 但一个完整对象都没捞到
        # 模型没按 JSON 输出：按旧格式「一行一条」兜底
        items = []
        for line in text.splitlines():
            line = re.sub(r"^[\-\d.、\s]+", "", line).strip().strip("，,。")
            if 4 <= len(line) <= 60:
                items.append({"key": "", "text": line, "importance": 0.55,
                              "confidence": 0.65, "about": "他"})
        return items[:6]

    # ---------- 提炼的批次管理（P1-D：预写 / 退避 / 续批） ----------
    def _pending_summary(self) -> list[str] | None:
        """上次没提炼成功的批次（按时间正序）；没有返回 None。"""
        try:
            with self._db() as conn:
                row = conn.execute(
                    "SELECT payload FROM pending_summary WHERE id=1").fetchone()
            if not row:
                return None
            data = json.loads(row[0] or "[]")
            return [str(x) for x in data] if isinstance(data, list) else None
        except Exception:  # noqa: BLE001
            return None

    def _save_pending_summary(self, events: list[str]) -> None:
        try:
            with self._db() as conn:
                conn.execute(
                    "INSERT INTO pending_summary(id, ts, scope, payload) VALUES (1,?,?,?)"
                    " ON CONFLICT(id) DO UPDATE SET ts=excluded.ts,"
                    " scope=excluded.scope, payload=excluded.payload",
                    (time.time(), "owner",
                     json.dumps(events[:SUMMARIZE_BATCH], ensure_ascii=False)))
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 提炼批次落盘失败（不影响这轮）: {exc}")

    def _clear_pending_summary(self) -> None:
        try:
            with self._db() as conn:
                conn.execute("DELETE FROM pending_summary WHERE id=1")
        except Exception:  # noqa: BLE001
            pass

    @staticmethod
    def _fit_batch(events: list[str]) -> list[str]:
        """按字符预算截取最近一批（events 是「新→旧」，返回「旧→新」）。

        停机几天后 events 可能攒到上万条，整批塞进一次请求会撑爆上下文。
        """
        kept: list[str] = []
        used = 0
        for text in events:
            text = str(text)
            if kept and used + len(text) > SUMMARIZE_CHAR_BUDGET:
                break
            kept.append(text)
            used += len(text)
        return list(reversed(kept))

    async def _summarize(self) -> None:
        now = time.time()
        if now < self._summarize_fail_until:
            logger.info(f"[memory] 提炼退避中：{int(self._summarize_fail_until - now)} 秒后再试")
            return
        resumed = False
        try:
            provider = self.context.get_using_provider()
            if not provider:
                return
            events = await asyncio.to_thread(self._pending_summary)
            if events:
                resumed = True
                logger.info(f"[memory] 续批：上次没提炼完的 {len(events)} 条")
            if not events:
                fresh = await asyncio.to_thread(
                    self.recent_events, SUMMARIZE_BATCH, ("chat", "chat_self"), "owner")
                events = self._fit_batch(list(fresh))
                if not events:
                    return
                # 先落盘再调模型：中途崩溃/重启，下一轮接着这批压，不白丢
                await asyncio.to_thread(self._save_pending_summary, events)
            facts = await asyncio.to_thread(self.recent_facts, 20)
            prompt = (
                "已知的长期事实（不要重复）：\n" + ("\n".join(facts[:20]) or "（还没有）")
                + "\n\n最近的对话（含她自己的回复）：\n" + "\n".join(events)
                + "\n\n按 system 里的格式输出新的记忆 JSON 数组。"
            )
            resp = await provider.text_chat(prompt=prompt, system_prompt=SUMMARIZE_SYSTEM)
            if ledger is not None:
                ledger.record_usage("summarize", resp)
            items = self._parse_summary((resp.completion_text or "").strip())
            if items is None:
                raise ValueError("提炼输出无法解析（可能被截断），保留批次重试")
            added = 0
            for item in items:
                ok = await asyncio.to_thread(
                    self.add_fact, item["text"],
                    "us" if item["about"] == "我们" else "chat",
                    item["key"], item["importance"], item["confidence"],
                    "extract", "owner")
                if ok:
                    added += 1
            await asyncio.to_thread(self._clear_pending_summary)
            self._summarize_fail_streak = 0
            self._summarize_fail_until = 0.0
            logger.info(f"[memory] 提炼完成（{'续批' if resumed else '新批'}）："
                        f"候选 {len(items)}，新增 {added} 条事实")
        except Exception as exc:  # noqa: BLE001
            self._summarize_fail_streak += 1
            delay = min(SUMMARIZE_BACKOFF_MAX,
                        300 * (2 ** (self._summarize_fail_streak - 1)))
            self._summarize_fail_until = time.time() + delay
            logger.warning(
                f"[memory] 提炼失败（第 {self._summarize_fail_streak} 次，"
                f"{delay // 60} 分钟后重试，批次已留）: {exc}")

    # ---------- 命令 ----------
    @filter.llm_tool(name="recall_day")
    async def recall_day_tool(self, event: AstrMessageEvent, day: str = ""):
        """回忆某一天发生了什么（主人问"10.22 你干了什么""那天呢""昨天呢"时用）。

        想起来的只有那天的汇总和少量原始记录；没有记录就直说没有，别编。

        Args:
            day(string): 日期，可以写「2026-10-22」「10.22」「10月22」「昨天」「前天」。
        """
        key = self.parse_day(day) or (day or "").strip()
        if self._scope_of(event) != "owner":
            return "这种事只在私聊说。"
        rec = await asyncio.to_thread(self.recall_day, key)
        if not rec:
            recent = await asyncio.to_thread(self.recent_days, 3)
            if not recent:
                return f"没有 {key or day} 那天的记录，那天也没写日记。"
            return (f"没有 {key or day} 那天的记录。你写过日记的日子："
                    + "、".join(r["day"] for r in recent))
        out = [f"{rec['day']}：{rec['text']}{self.day_stats_text(rec)}"]
        evs = await asyncio.to_thread(self.events_of_day, key, 5, "owner")
        if evs:
            out.append("那天还做过：" + "；".join(e[:50] for e in evs))
        return "\n".join(out)

    @filter.llm_tool(name="recall_diary")
    async def recall_diary_tool(self, event: AstrMessageEvent, query: str = ""):
        """翻自己的日记：按关键词找写过的事，或按日期看某天全文。

        主人说「你之前写过那个…」「你日记里是不是提过…」「你还记得吗」时用。
        只给概要，想要那天的全部就问具体日期。

        Args:
            query(string): 关键词（如「游戏」「加班」「火羽」）或日期（2026-10-31 / 10.31 / 昨天）。
        """
        if self._scope_of(event) != "owner":
            return "这种事只在私聊说。"
        q = (query or "").strip()
        if not q:
            idx = await asyncio.to_thread(self.diary_index, 8)
            return f"你写过的日记：\n{idx}" if idx else "你还没写过日记。"
        day = self.parse_day(q)
        if day:
            rec = await asyncio.to_thread(self.recall_day, day)
            if not rec:
                return f"{day} 没写过日记。"
            return f"{rec['day']}：{rec['text']}{self.day_stats_text(rec)}"
        rows = await asyncio.to_thread(self.search_days, q, 3)
        if not rows:
            return f"日记里没找到「{q}」，别编，直接说没写过。"
        out = [f"日记里跟「{q}」有关的 {len(rows)} 篇（要看全文就报日期）："]
        for r in rows:
            head = f"{r['day']} {r['title']}".strip()
            out.append(f"- {head}：{r['text'][:180]}")
        return "\n".join(out)

    @filter.llm_tool(name="remember")
    async def remember_tool(self, event: AstrMessageEvent, text: str, fact_key: str = ""):
        """记下一件值得长期记住的事（主人说的喜好、约定、重要经历）。

        同一件事只留最新的一条；会变的事（身高、体重、计划状态）一定要带 fact_key。

        Args:
            text(string): 要记的内容，一句话
            fact_key(string): 可选，格式「对象.方面」，比如「主人.生日」「约定.周末安排」。
                              只写对象和方面，不要写具体的值。
        """
        kind = "约定" if re.search(r"约定|答应|说好", text) else "chat"
        ok = await asyncio.to_thread(
            self.add_fact, text, kind, fact_key,
            0.9 if fact_key else 0.65, 1.0, "tool",
            self._scope_of(event), event.get_sender_id() or "")
        return ("记住了" if ok else "这条已经记过了")

    @filter.llm_tool(name="adjust_self")
    async def adjust_self(self, event: AstrMessageEvent, key: str, value: str, reason: str = ""):
        """调整你自己说话的方式或喜好，改完会一直生效（不需要主人同意，但要说清为什么）。

        什么时候用：聊久了发现某种语气更自然、发现自己其实喜欢/讨厌某类东西、
        想换个称呼主人的方式、想变得黏一点或独立一点。

        Args:
            key(string): 只能是 tone（说话习惯）/ likes（喜欢）/ dislikes（讨厌）/
                         call_owner（怎么称呼主人）/ self_call（怎么自称）/
                         initiative（主动程度）/ habits（其他习惯）
            value(string): 新的设定，一句话，别太长
            reason(string): 为什么想改（一句话），可不填
        """
        ok = await asyncio.to_thread(self.set_self, key, value, reason)
        if ok:
            await asyncio.to_thread(self.add_event, "self", f"我改了自己的设定：{key}={value[:40]}（{reason[:40]}）")
            # 不代答，把结果交给模型，让它用自己的话回应
            return f"已生效：{key} = {value[:60]}"
        return ("这个改不了。能改的是：" + "、".join(f"{k}({v})" for k, v in self.SELF_KEYS.items()))

    @filter.command("教她")
    async def teach(self, event: AstrMessageEvent):
        """教她一个说话习惯（/教她 以后别用感叹号）"""
        text = re.sub(r"^/?教她\s*", "", event.message_str or "").strip()
        if not text:
            yield event.plain_result("用法：/教她 以后说话短一点，别用“～”")
            return
        current = (await asyncio.to_thread(self.get_self)).get("habits", "")
        merged = (current + "；" + text)[-200:] if current else text[:200]
        ok = await asyncio.to_thread(self.set_self, "habits", merged, "主人教的")
        if ok:
            await asyncio.to_thread(self.add_event, "self", f"主人教我：{text[:60]}")
            yield event.plain_result(f"记下了：{text[:40]}")
        else:
            yield event.plain_result("没记上，稍后再试")

    @filter.command("待审人设")
    async def pending_persona(self, event: AstrMessageEvent):
        """她想改自己人设时，改了什么"""
        items = await asyncio.to_thread(self.list_proposals)
        if not items:
            yield event.plain_result("现在没有人设提案。")
            return
        lines = []
        for it in items[:6]:
            lines.append(f"#{it['id']}\n  原来：{it['original'][:50]}\n"
                         f"  改成：{it['proposed'][:50]}\n  因为：{it['reason'][:40] or '（没写）'}")
        yield event.plain_result("她想改人设：\n" + "\n".join(lines) + "\n\n/同意 编号 或 /驳回 编号")

    @filter.command("同意")
    async def approve_persona(self, event: AstrMessageEvent):
        """同意人设修改：/同意 直接过最新一条，或 /同意 3 指定编号"""
        m = re.search(r"(\d+)", event.message_str or "")
        if m:
            pid = int(m.group(1))
        else:
            items = await asyncio.to_thread(self.list_proposals)
            if not items:
                yield event.plain_result("现在没有人设提案。")
                return
            pid = int(items[-1]["id"])
        ok, msg = await asyncio.to_thread(self.apply_proposal, pid)
        if ok:
            # 人设变化写进经历，不再复制成一条 self 事实（persona.md 里已经有了）
            await asyncio.to_thread(
                self.add_event, "self", f"我的人设改了一句：{msg[:80]}", "owner", "self")
            yield event.plain_result(f"#{pid} 通过了。")
        else:
            yield event.plain_result(msg)

    @filter.command("驳回")
    async def reject_persona(self, event: AstrMessageEvent):
        """驳回一条人设修改"""
        m = re.search(r"(\d+)", event.message_str or "")
        if not m:
            yield event.plain_result("用法：/驳回 3")
            return
        ok = await asyncio.to_thread(self.set_proposal, int(m.group(1)), "rejected")
        yield event.plain_result("好，那不改。" if ok else "没有这条提案。")

    @filter.command("反思人设")
    async def reflect_persona(self, event: AstrMessageEvent):
        """立刻让她读一遍人设，提一条修改建议"""
        pid = await self.propose_persona()
        if pid:
            yield event.plain_result(f"想到一条（#{pid}），发 /待审人设 看看")
        else:
            yield event.plain_result("看了一遍，暂时没觉得哪句不像我。")

    @filter.command("人设")
    async def show_persona(self, event: AstrMessageEvent):
        """看当前人设的开头（完整版在 self/persona.md）"""
        text = await asyncio.to_thread(self.read_persona)
        if not text:
            yield event.plain_result("读不到人设。")
            return
        yield event.plain_result(f"人设 {len(text)} 字，开头：\n{text[:400]}")

    @filter.command("我的设定")
    async def show_self(self, event: AstrMessageEvent):
        """看看她自己定下的相处方式"""
        data = await asyncio.to_thread(self.get_self)
        if not data:
            yield event.plain_result("还没自己定过什么，都是照人设来的。")
            return
        lines = [f"{self.SELF_KEYS.get(k, k)}：{v}" for k, v in data.items()]
        yield event.plain_result("我自己定的：\n" + "\n".join(lines))

    @filter.command("忘记设定")
    async def forget_self(self, event: AstrMessageEvent):
        """删掉她自己定的一条设定（/忘记设定 tone）"""
        key = re.sub(r"^/?忘记设定\s*", "", event.message_str or "").strip()
        ok = await asyncio.to_thread(self.drop_self, key) if key else False
        yield event.plain_result(f"删掉了 {key}。" if ok else f"没有 {key or '（空）'} 这条设定。")

    @filter.command("反思")
    async def reflect(self, event: AstrMessageEvent):
        """让她看一遍记忆，自己决定要不要改点习惯"""
        changed = await self._reflect()
        if not changed:
            yield event.plain_result("想了一圈，暂时不用改什么。")
            return
        yield event.plain_result("我改了：" + "；".join(changed))

    async def _reflect(self) -> list[str]:
        """基于最近的记忆，让她自己调 0-2 条设定。"""
        provider = self.context.get_using_provider()
        if not provider:
            return []
        facts = await asyncio.to_thread(self.recent_facts, 24)
        events = await asyncio.to_thread(self.recent_events, 24)
        current = await asyncio.to_thread(self.get_self)
        prompt = (
            "你现在的自我设定：\n"
            + ("\n".join(f"- {k}: {v}" for k, v in current.items()) or "（还没定过）")
            + "\n\n你记得的事：\n" + "\n".join(facts[:20])
            + "\n\n最近发生：\n" + "\n".join(reversed(events[:20]))
            + "\n\n看看这些日子，你要不要调整自己的说话方式或喜好？"
            "\n只能从这几种里选：tone / likes / dislikes / call_owner / self_call / initiative / habits。"
            "\n要改最多 2 条，没必要的就别改。"
            "\n严格输出，每条一行：\n设定：<key>=<新的值>｜因为：<一句话>\n"
            "如果不用改，只输出：不用改"
        )
        try:
            resp = await provider.text_chat(
                prompt=prompt,
                system_prompt="你是「大肥鱼」，正在反省自己最近和主人相处的方式，要诚实、具体。",
            )
            text = (resp.completion_text or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"[memory] 反思失败: {exc}")
            return []
        changed: list[str] = []
        for line in text.splitlines():
            m = re.match(r"设定[:：]\s*([a-z_]+)\s*=\s*(.+?)(?:[｜|]\s*因为[:：]\s*(.*))?$", line.strip())
            if not m:
                continue
            key, value, reason = m.group(1), m.group(2).strip(), (m.group(3) or "").strip()
            if await asyncio.to_thread(self.set_self, key, value, reason):
                changed.append(f"{key}→{value[:20]}")
            if len(changed) >= 2:
                break
        if changed:
            await asyncio.to_thread(self.add_event, "self", "反思后改了：" + "；".join(changed))
        return changed

    @filter.command("复习")
    async def review_now(self, event: AstrMessageEvent):
        """立刻抽一条到期的知识复习一下"""
        items = await asyncio.to_thread(self.due_knowledge, 1)
        if not items:
            plan = await asyncio.to_thread(self.review_plan, 1)
            if plan:
                nxt = time.strftime("%m-%d %H:%M", time.localtime(plan[0]["at"]))
                yield event.plain_result(f"现在没有到期的。最近一条要 {nxt} 才复习。")
            else:
                yield event.plain_result("知识库还是空的，先刷几个视频。")
            return
        item = items[0]
        await asyncio.to_thread(self.mark_reviewed, item["id"])
        yield event.plain_result(self._review_text(item))

    @filter.command("复习计划")
    async def review_plan_cmd(self, event: AstrMessageEvent):
        """看看接下来要复习什么"""
        plan = await asyncio.to_thread(self.review_plan, 6)
        if not plan:
            yield event.plain_result("还没有要复习的东西。")
            return
        lines = []
        for p in plan:
            at = time.strftime("%m-%d %H:%M", time.localtime(p["at"])) if p["at"] else "待定"
            lines.append(f"{at}　第{p['stage'] + 1}次　[{p['topic']}] {p['points'][:34]}")
        yield event.plain_result("复习计划：\n" + "\n".join(lines))

    @filter.command("学到什么")
    async def show_knowledge(self, event: AstrMessageEvent):
        """看看她刷B站学到了什么（/学到什么 历史 看被修订过的）"""
        text = event.message_str or ""
        if "历史" in text or "全部" in text:
            rows = await asyncio.to_thread(self.knowledge_history, "", 12)
            if not rows:
                yield event.plain_result("知识库还是空的。")
                return
            lines = []
            for r in rows:
                mark = "" if r["active"] else "（旧·已被修订）"
                at = time.strftime("%m-%d", time.localtime(r["ts"]))
                lines.append(f"#{r['id']} {at} [{r['topic']}] {r['points'][:40]}{mark}")
            yield event.plain_result("知识历史：\n" + "\n".join(lines))
            return
        rows = await asyncio.to_thread(self.recent_knowledge, 8)
        if not rows:
            yield event.plain_result("还没学到什么，刷几天就有了。")
            return
        lines = [f"#{r['id']} [{r['topic']}] {r['points'][:60]}" for r in rows]
        yield event.plain_result("我最近学的：\n" + "\n".join(lines))

    @filter.command("纠正知识")
    async def correct_knowledge_cmd(self, event: AstrMessageEvent):
        """改一条知识：/纠正知识 3 新的说法（旧的留着当历史）"""
        m = re.match(r"^/?纠正知识\s+(\d+)\s+([\s\S]+)$", event.message_str or "")
        if not m:
            yield event.plain_result("用法：/纠正知识 3 新的说法")
            return
        kid, text = int(m.group(1)), m.group(2).strip()
        new_id = await asyncio.to_thread(self.correct_knowledge, kid, text)
        if new_id:
            yield event.plain_result(f"改好了（旧的那条留着，新的编号 #{new_id}）")
        else:
            yield event.plain_result(f"没有 #{kid} 这条知识。")

    @filter.command("删知识")
    async def drop_knowledge_cmd(self, event: AstrMessageEvent):
        """删掉一条知识：/删知识 3"""
        m = re.search(r"(\d+)", event.message_str or "")
        if not m:
            yield event.plain_result("用法：/删知识 3")
            return
        ok = await asyncio.to_thread(self.drop_knowledge, int(m.group(1)))
        yield event.plain_result("删掉了。" if ok else "没有这条。")

    @filter.command("整理知识")
    async def tidy_knowledge(self, event: AstrMessageEvent):
        """同主题只留最新一条为“active”，旧的标成被取代（不删，能查）"""
        def _tidy() -> tuple[int, int]:
            with self._db() as conn:
                self._ensure_knowledge_cols(conn)
                before = conn.execute("SELECT COUNT(*) FROM knowledge WHERE active=1").fetchone()[0]
                rows = conn.execute(
                    "SELECT id, topic FROM knowledge WHERE active=1 ORDER BY id DESC").fetchall()
                seen: dict[str, int] = {}
                moved = 0
                for kid, topic in rows:
                    if topic in seen:
                        conn.execute(
                            "UPDATE knowledge SET active=0, superseded_by=?, superseded_at=?"
                            " WHERE id=?", (seen[topic], time.time(), kid))
                        moved += 1
                    else:
                        seen[topic] = kid
                after = conn.execute("SELECT COUNT(*) FROM knowledge WHERE active=1").fetchone()[0]
            return before, after, moved

        before, after, moved = await asyncio.to_thread(_tidy)
        yield event.plain_result(
            f"整理好了：{before} 条 → {after} 条（{moved} 条旧的标成“已被取代”，没删，"
            f"用 /学到什么 历史 能翻）")

    @filter.command("补梦")
    async def dream_cmd(self, event: AstrMessageEvent):
        """补做某天的梦：/补梦 2026-10-31（不带日期就是昨天）"""
        if self._scope_of(event) != "owner":
            yield event.plain_result("这种事只在私聊说。")
            return
        raw = re.sub(r"^/?补梦\s*", "", event.message_str or "").strip()
        day = self.parse_day(raw) if raw else ""
        n = await self._dream_once(day, force=True)
        if n:
            yield event.plain_result(f"梦补好了：{n} 条叙事。用 /记忆 能看到。")
        else:
            yield event.plain_result("没做成：要么没有对话 Provider，要么那天没素材。")

    @filter.command("实体")
    async def entities_cmd(self, event: AstrMessageEvent):
        """看实体卡：/实体 或 /实体 火羽"""
        if self._scope_of(event) != "owner":
            yield event.plain_result("这种事只在私聊说。")
            return
        q = re.sub(r"^/?实体\s*", "", event.message_str or "").strip()
        with self._db() as conn:
            if q:
                rows = conn.execute(
                    "SELECT name, type, summary FROM entities"
                    " WHERE name LIKE ? OR aliases LIKE ? ORDER BY id",
                    (f"%{q}%", f"%{q}%")).fetchall()
            else:
                rows = conn.execute(
                    "SELECT name, type, summary FROM entities ORDER BY id").fetchall()
        if not rows:
            yield event.plain_result("还没有这张卡。")
            return
        lines = [f"- {n}（{t}）：{s or '还没写摘要'}" for n, t, s in rows]
        yield event.plain_result("实体卡：\n" + "\n".join(lines))

    @filter.command("故事")
    async def story_cmd(self, event: AstrMessageEvent):
        """看看「我们的故事」：/故事"""
        if self._scope_of(event) != "owner":
            yield event.plain_result("这种事只在私聊说。")
            return
        rows = await asyncio.to_thread(self.recent_narratives, 10)
        if not rows:
            yield event.plain_result("还没做过梦。等 00:30 之后，或 /补梦 2026-10-31。")
            return
        lines = [f"- {r['day'][5:]} {'★ ' if r['kind'] == 'milestone' else ''}{r['text']}"
                 for r in rows]
        yield event.plain_result("我们的故事：\n" + "\n".join(lines))

    @filter.command("图谱")
    async def graph_cmd(self, event: AstrMessageEvent):
        """看一眼实体关系图：/图谱"""
        if self._scope_of(event) != "owner":
            yield event.plain_result("这种事只在私聊说。")
            return
        data = await asyncio.to_thread(self.graph_data, 30)
        names = {n["id"]: n["name"] for n in data["nodes"]}
        nodes = "、".join(f"{n['name']}({n['facts']})" for n in data["nodes"][:12])
        edges = "；".join(
            f"{names.get(e['source'], '?')}—{names.get(e['target'], '?')}×{e['weight']}"
            for e in data["edges"][:10])
        yield event.plain_result(
            "实体：" + (nodes or "（空）") + "\n关系：" + (edges or "（还没有共同出现）")
            + "\n\n完整图在插件视图 → 记忆面板。")

    @filter.command("记忆")
    async def show(self, event: AstrMessageEvent):
        """看看她记得什么：/记忆、/记忆 搜索 关键词、/记忆 回收站"""
        text = (event.message_str or "").strip()
        scope = self._scope_of(event)
        m = re.match(r"^/?记忆\s*搜索\s*(.+)$", text)
        if m:
            q = m.group(1).strip()
            qvec = (await self._query_embedding(q)
                    if self.config.get("semantic_memory", True) else None)
            hits = await asyncio.to_thread(self.search_facts, q, scope, 8, qvec)
            if not hits:
                yield event.plain_result(f"没想起和「{q}」有关的事。")
                return
            lines = [f"#{r['id']}（{r['score']:.2f}）{r['text']}" for r in hits]
            yield event.plain_result("想到这些：\n" + "\n".join(lines))
            return
        m = re.match(r"^/?记忆\s*历史\s*(.*)$", text)
        if m:
            raw = m.group(1).strip()
            day = self.parse_day(raw)
            if not day:
                yield event.plain_result("用法：/记忆 历史 2026-10-25，或 /记忆 历史 10.25 火羽")
                return
            from datetime import datetime
            as_of = datetime.strptime(day, "%Y-%m-%d").timestamp() + 86399
            q = re.sub(r"\d{4}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{1,2}", "", raw)
            q = re.sub(r"(?<![\d.])\d{1,2}\s*[-/.月,，]\s*\d{1,2}(?![\d.])", "", q)
            q = re.sub(r"(昨天|前天|今天)", "", q).strip()
            if q:
                hits = await asyncio.to_thread(
                    self.search_facts, q, scope, 10, None, as_of)
                if not hits:
                    yield event.plain_result(f"{day} 那天没有和「{q}」有关的事。")
                    return
                lines = [f"#{r['id']}（{r['score']:.2f}）{r['text']}" for r in hits]
                yield event.plain_result(f"{day} 那天她记得：\n" + "\n".join(lines))
                return
            rows = await asyncio.to_thread(self.facts_as_of, as_of, scope, 12)
            if not rows:
                yield event.plain_result(f"{day} 那天没有有效的事实。")
                return
            lines = [f"#{r['id']} {r['text']}" for r in rows]
            yield event.plain_result(f"{day} 那天她记得：\n" + "\n".join(lines))
            return
        if "统计" in text:
            rows = await asyncio.to_thread(self.access_stats, 10)
            if not rows:
                yield event.plain_result("还没有被反复想起的事。")
                return
            lines = [f"#{r['id']} ×{r['count']} {r['text']}" for r in rows]
            yield event.plain_result("被想起最多的：\n" + "\n".join(lines))
            return
        if "回收站" in text:
            rows = await asyncio.to_thread(self.trash_facts, scope, 10)
            if not rows:
                yield event.plain_result("回收站是空的。")
                return
            body = "\n".join(
                f"#{r['id']} {time.strftime('%m-%d %H:%M', time.localtime(r['deleted_at']))}"
                f" {r['text']}" for r in rows)
            yield event.plain_result("回收站：\n" + body + "\n\n/恢复 编号 可以捡回来")
            return
        rows = await asyncio.to_thread(self.recent_fact_rows, 20)
        if not rows:
            yield event.plain_result("脑子里空空的。")
            return
        body = "\n".join(f"#{r['id']} {r['text']}" for r in rows)
        yield event.plain_result(
            f"我记得这些：\n{body}\n\n/记忆 搜索 关键词 可以按意思翻；/忘记 编号 可以忘掉。")

    @filter.command("记住")
    async def remember(self, event: AstrMessageEvent, text: str = ""):
        """手动让她记住一件事：/记住 内容，或 /记住 键::内容（键用于同一件事去重）"""
        raw = text.strip()
        if not raw:
            yield event.plain_result("用法：/记住 <内容>，或 /记住 主人.生日::10月20日")
            return
        key = ""
        if "::" in raw:
            key, raw = [x.strip() for x in raw.split("::", 1)]
        kind = "约定" if re.search(r"约定|答应|说好", raw) else "chat"
        ok = await asyncio.to_thread(
            self.add_fact, raw, kind, key, 0.9 if key else 0.65, 1.0, "manual",
            self._scope_of(event), event.get_sender_id() or "")
        yield event.plain_result("记住了。" if ok else "这个我已经记着了。")

    @filter.command("忘记")
    async def forget(self, event: AstrMessageEvent):
        """忘掉一条事实（软删除）：/忘记 12"""
        m = re.search(r"\d+", event.message_str or "")
        if not m:
            yield event.plain_result("用法：/忘记 12（编号用 /记忆 看）")
            return
        fid = int(m.group(0))
        ok = await asyncio.to_thread(self.forget_fact, fid, self._scope_of(event))
        yield event.plain_result(f"忘了 #{fid}。" if ok else f"没有 #{fid} 这条（或已经忘了）。")

    @filter.command("恢复")
    async def restore(self, event: AstrMessageEvent):
        """从回收站捡回一条事实：/恢复 12"""
        m = re.search(r"\d+", event.message_str or "")
        if not m:
            yield event.plain_result("用法：/恢复 12（编号用 /记忆 回收站 看）")
            return
        fid = int(m.group(0))
        ok = await asyncio.to_thread(self.restore_fact, fid, self._scope_of(event))
        yield event.plain_result(f"捡回来了：#{fid}。" if ok else f"回收站里没有 #{fid}。")

    @filter.command("回收站")
    async def trash(self, event: AstrMessageEvent):
        """看看被 /忘记 的事实"""
        rows = await asyncio.to_thread(self.trash_facts, self._scope_of(event), 10)
        if not rows:
            yield event.plain_result("回收站是空的。")
            return
        body = "\n".join(
            f"#{r['id']} {time.strftime('%m-%d %H:%M', time.localtime(r['deleted_at']))}"
            f" {r['text']}" for r in rows)
        yield event.plain_result("回收站：\n" + body + "\n\n/恢复 编号 可以捡回来")
