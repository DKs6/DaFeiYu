# astrbot_plugin_qqmind 借鉴评估

> 评估对象：<https://github.com/DanDingBenShao/astrbot_plugin_qqmind>（v0.3.7，MIT，纯标准库）
> 评估时间：2026-11-02
> 方法：读 README + `_conf_schema.json` + `core/*.py` 全部模块 + `main.py` 前 2400 行；对照本机 `dafeiyu_memory` / `dafeiyu_human` / `dafeiyu_proactive` 源码与 `memory.db` 实测数据
> 上一份同类文档：[记忆系统调研.md](记忆系统调研.md)（本文只补它没覆盖的部分，不重复记忆召回打分那套结论）

---

## 0. 结论（给赶时间的人）

**一句话**：qqmind 的**记忆**大肥鱼基本都有，甚至更细（双时态、实体卡、叙事、心情）；它真正领先的是**成本工程**——注入契约、token 账本、编译式压缩、退化护栏。这三块大肥鱼现在基本是零。

| 序号 | 抄什么 | 为什么 | 成本 | 收益 |
| --- | --- | --- | --- | --- |
| **P0-A** | 动态记忆从 `system_prompt` 搬到 `extra_user_content_parts`（`mark_as_temp`） | 现在每轮改 system prompt，DeepSeek 前缀缓存**全灭** | 半天 | 输入 token 账单降一个数量级（缓存命中价约 1/10） |
| **P0-B** | 每日 token 账本 + 预算熔断 | 现在完全不知道一天烧多少；`resp.usage` 白白丢掉 | 1 天 | 成本可见、可控；顺手拿到缓存命中率 |
| **P1-C** | 日记「标题常驻 + 二字组 FTS 检索 + 按需展开」 | 她写了 11 天日记、450 条知识，但**只能按日期**翻，没法按话题想起来 | 1–2 天 | 日记/知识第一次真正参与对话 |
| **P1-D** | 压缩管线工程化（pending 预写、退避、截断 salvage、合法空≠失败） | 现在的 `_summarize` 失败就只 warning，没有重试纪律 | 0.5 天 | 抄代码不抄功能，纯稳健性 |
| **P2-E** | 分条升级（34 列宽度感知 + 颜文字合并 + 硬截断） | `dafeiyu_human` 按标点切，长句会超屏 | 2 小时 | 手机上看她说话更像人 |
| **P2-F** | 判读门（浅层判「是不是在跟 AI 说话」） | **现在用不上**：`events` 表 1944 条全是 `owner` 私聊，零群聊 | 不建议现在做 | 等她进群再抄 |

**不建议抄**：好感度系统、公共群记忆、人格槽位/篇章库、非思考副本、四档套餐配置面。理由见 §4。

---

## 1. qqmind 到底是什么（去掉 README 的包装）

三个挂点，全部在 `main.py`，算法在 `core/`：

```
event_message_type(ALL)  →  on_message      判读门：判否 → should_call_llm(True)，主模型不跑
on_llm_request           →  inject_memory   注入：画像/记忆/日记目录
on_llm_response          →  persist_round   落盘：写窗口、溢出压缩、记账、刷新额度
```

- **四档套餐（light/full/layered/advanced）只是「读多少条 + 判不判」的参数组合**，不是四套架构。
- 真正省钱的不是记忆，是那句「98.6% 的判读结论是『否』」——群聊里绝大多数消息根本不需要跑主模型。**这是群机器人的问题，不是私聊陪伴机器人的问题。**
- 代码质量：`core/*.py` 不 import 平台、不 import 网络，可单测；`main.py` 是编排层。这点值得学。

---

## 2. 大肥鱼现状对照（实测，不是印象）

数据来自 `DaFeiYu/self/memory/memory.db`（1.2 MB）与源码：

| 维度 | qqmind | 大肥鱼现状 | 差距 |
| --- | --- | --- | --- |
| 注入位置 | 私聊走 `extra_user_content_parts` + `mark_as_temp()`；群聊仍 `system_prompt`（半迁移） | 拼进 `req.system_prompt` 尾部（[main.py:1930](../qq/astrbot/data/plugins/dafeiyu_memory/main.py#L1930-L1936)） | **缓存失效**（P0-A） |
| token 账本 | `DailyBudget`：日/分群/分型 `in_hit` `in_miss` `out`，原子写 | 无。`resp.usage` 从未读 | **零可见性**（P0-B） |
| 日记 | 三层（标题/概要/原文）+ FTS5 二字组 BM25 + 证据链 | `days` 表 11 条，正文 = 日记；只有 `recall_day`（按日期） | 只能按日期（P1-C） |
| 知识 | 无知识库，只有日记 | `knowledge` 450 条，`search_knowledge` 词法 top3 | 反而更强 |
| 事实 | 画像 JSON + 池 | `facts` 1752 条（其中 `learn` 1664 被排除召回，实际可召回 ~88 条） | 更强 |
| 压缩 | 池化批量（1000 条/批）、pending 预写、退避、salvage | 每 20 条一次 `_summarize`（[main.py:1955](../qq/astrbot/data/plugins/dafeiyu_memory/main.py#L1955)） | 缺工程纪律（P1-D） |
| 分条 | 34 半角列宽、颜文字不断行、总字数硬截断 | 按 `。！？…` 切，最多 4 条（[main.py:118](../qq/astrbot/data/plugins/dafeiyu_human/main.py#L118-L134)） | 长句超屏（P2-E） |
| 判读门 | 三态判读 + 监控期状态机 + fail-closed | 无 | **用不上**（零群聊） |
| 心情 | 无 | 每轮一次小调用（≥20s 节流，[main.py:194](../qq/astrbot/data/plugins/dafeiyu_memory/main.py#L194-L247)） | 大肥鱼更强 |
| 主动搭话 | 白名单 + 好感度阈值 + 7 天冷却 | 45–150 分钟随机 + 便宜时段 + 静默（[proactive/main.py:27](../qq/astrbot/data/plugins/dafeiyu_proactive/main.py#L27-L36)） | 各有侧重 |

**关键实测**：`events` 表 1944 条，`scope` 全部是 `owner`；`platform` 只有一个 `qq-napcat`。她实质上是**私人陪伴机器人**，群聊判读门没有用户。

---

## 3. 值得抄的

### P0-A｜动态注入搬出 system prompt（半天，收益最确定）

**问题**：`inject_memory` 每轮把事实/心情/事件/叙事拼进 `req.system_prompt` 尾部。system 是消息数组的第一条，**前缀一变，后面整段历史全部缓存失效**。DeepSeek 的磁盘缓存是自动的、按前缀精确匹配，缓存命中价约为未命中的 1/10。也就是说：现在每轮都在按全价重买「人设 + 全部对话历史」。

**证据（本机 AstrBot 4.29.1）**：
- `TextPart(...).mark_as_temp()` 存在：`astrbot/core/agent/message.py:68-77`
- `_no_save` 的 part 不会写进会话历史：`astrbot/core/pipeline/process_stage/method/agent_sub_stages/internal.py:521`
- 官方自己就这么干：`builtin_stars/astrbot/group_chat_context.py:194-197`、`astr_main_agent.py:1035`（时间戳）

**做法**（改 `dafeiyu_memory/main.py` 的 `inject_memory` 结尾）：

```python
from astrbot.core.agent.message import TextPart

# 删掉：base = req.system_prompt ... re.sub(marker) ... req.system_prompt = ...
if block:
    text = "\n\n".join(block)
    parts = req.extra_user_content_parts
    # 工具循环会多次触发 on_llm_request；按 req 去重，别按 event 去重
    if not any(isinstance(p, TextPart) and "【你记得的事】" in (p.text or "")
               for p in parts):
        parts.append(TextPart(text=text).mark_as_temp())
```

**注意**：
- **只搬易变块**（事实/事件/心情/叙事/实体）。人设、语气规则、"不要提 QQ 号"这类硬规则留在 system——temp part 挂在用户消息后面，指令权重比 system 弱。
- 顺手去掉 `<!-- dafeiyu-memory:start -->` 那套正则去重（`main.py:1931`），它对缓存也没好处。
- 行为不变：现在这块本来也不进历史（system 首条被跳过保存）；改完仍不进历史。

**怎么验收**（必须先做 P0-B，否则没有数据）：连续 20 轮聊天，比 `input_cached / (input_cached + input_other)`。改之前应接近 0%，改之后正常应到 70–90%（首轮冷启动除外）。

**风险**：如果 her 在工具循环里连续多轮调用，temp part 每轮都会重新带上（每轮都付一次这几百 token），但那是增量、不是把历史重买一遍，仍然划算。

---

### P0-B｜token 账本 + 预算熔断（1 天）

抄 `core/budget.py` 的**形状**（不是抄 JSON 落盘——大肥鱼已经有 sqlite）：

| qqmind 字段 | 大肥鱼落法 |
| --- | --- |
| `day` + 跨日 roll | `token_ledger(ts, day, kind, in_miss, in_hit, out)` 按 `ts` 聚合，不用 roll |
| `per_group` | 换成 `kind`：`reply` / `mood` / `summarize` / `dream` / `proactive` / `bili` |
| `usage_bucket` | `input_other` / `input_cached` / `output` 三列，直接来自 `TokenUsage` |
| `exhausted()` / `remaining()` | `SELECT sum(...) WHERE ts >= 今日零点` |
| 写失败不炸链 | try/except 包住，只 warning |

`resp.usage` 是 `TokenUsage`（`astrbot/core/provider/entities.py:323-351`），字段正好是 `input_other` / `input_cached` / `output`，不需要自己估：

```python
@filter.on_llm_response()
async def ledger(self, event, resp) -> None:
    u = getattr(resp, "usage", None)
    if u is None:
        return
    await asyncio.to_thread(
        self.ledger_add, "reply",
        int(u.input_other or 0), int(u.input_cached or 0), int(u.output or 0))
```

辅助调用（心情判断、`_summarize`、梦、日报）也各自记一条 `kind`——**这是唯一能回答「心情判断一天烧多少」的办法**。

熔断的大肥鱼版本（qqmind 是"降级只回 @"，单聊没有 @ 可降）：
- 超预算 → 关语音合成、停 B 站 session、主动搭话间隔翻倍、心情判断降到每 5 轮一次
- `/账单` 看今日/近 7 天分型用量，`/账单 关` 临时解除熔断

---

### P1-C｜日记三层化 + 二字组 FTS（1–2 天）

**现状**：`self/notes/diary/*.md` 11 个文件（均 1 KB），`days` 表 11 条；她能按日期回忆（`recall_day`），但问她「上次聊到的那个游戏」时，唯一的路径是 `search_knowledge`（只搜 `knowledge` 表），日记本身没被检索。

**qqmind 的做法**（`core/diary.py` + `core/fts_zh.py`，纯 sqlite，零依赖）：
- 表：`title` / `tags` / `summary`（概要）/ `content`（原文选段）+ `grams`（二字组）
- 注入只放**标题行**：`headers_for_prompt(10)` ≈ 10 行 ≈ 60–80 token
- 检索：`grams_query` 把查询切成相邻二字组 OR，`bm25()` 排序；单字查询回落 `LIKE`
- 展开：日记行尾标 `▷` 表示有原文，模型输出 `<看日记"#12">` 才展开全文（最多 1 篇 + 证据消息 ±3 条）

**为什么对大肥鱼值**：她的日记是最好的第一人称素材（"给主人 / 给自己"两本），现在写完就躺在磁盘里。加标题 + 检索之后，她才有可能在聊天里自然提起"前天写的那个"。

**最小落法**（不动现有 schema）：
1. `days` 表加 `title` / `tags` / `grams` 三列；写日记时让模型顺手输出 10 字标题 + 2–5 个标签（`bili/plugin/parts/report.py` 生成日记的地方加字段）
2. 建 `days_fts` 虚表（external content + 触发器，照 `diary.py:_SCHEMA` 抄）
3. 注入块加 8 行标题目录（`11-01 半夜的机房` 这种）
4. 新增 `@filter.llm_tool(name="recall_diary")`：参数 `query`（关键词）或 `day`（日期），返回概要；模型再要全文就返回 `content`

**中文 FTS 的坑（qqmind 已踩过，直接抄）**：`unicode61` 不切汉字，整句是一个 token，BM25 全废；`trigram` 要求 ≥3 字符，两字词（加班/火锅）用不了。所以必须存**相邻二字组**。代码 20 行，见 `core/fts_zh.py`。

---

### P1-D｜压缩管线工程化（0.5 天，纯稳健性）

大肥鱼的 `_summarize`（`main.py:2019`）每次失败只 `logger.warning`，下一轮再撞；`dream_loop` 同理。qqmind 的 `core/pool.py` 有五条纪律值得照抄：

| 纪律 | qqmind 实现 | 大肥鱼对应改法 |
| --- | --- | --- |
| **写前预写** | 取批前写 `pool_public.pending.json`，成功才 `confirm_taken()` | `_summarize` 取 40 条事件后先落 `pending_summary`，成功删 |
| **失败退避** | 5→10→20→40→60 min 指数退避 | `_summarize` 失败后设 `_fail_until`，别每 20 条就重试 |
| **截断 salvage** | `_salvage_json_array` 括号配平，捞回已完整对象 | 提炼 JSON 被 `max_tokens` 截断时，别整批丢 |
| **合法空 ≠ 失败** | `[]` 正常交割清池；`None` 才回池 | 模型说"这轮没有值得记的"要当成功，否则永远压不掉 |
| **单批上限** | `take_batch(trigger_msgs)`，防停机后池子涨到 3000 条一次撑爆上下文 | 压缩前按 token 预算切批，别按条数硬塞 |

这些不是"功能"，是"把 LLM 当不可靠组件"的写法。抄过来只增加代码，不增加模型调用。

---

### P2-E｜分条升级（2 小时）

`dafeiyu_human` 按标点切句、最多 4 条，但没有**显示宽度**概念：一句 40 个汉字在手机上就折成两行，观感变成"她发了一条长消息"，不是"两条短消息"。qqmind 的 `split_bubbles`（`core/core.py`）多三件事：

1. 按 **34 半角列**（≈17 个全角字）折行，断点优先落在标点/空格
2. **颜文字不断行**：上一行括号没闭合就把两行接回去（`merge_broken_kaomoji`）
3. **总字数硬截断**：超预算按气泡凑，截断处补省略号——防 deepseek 写攻略长文

第 3 条对 `bili` 评论区同样有用（那边已经有 `bili_style.py` 做八股检测，可以并列）。

---

### P2-F｜判读门（等她进群再做）

**现在不做**：`events` 1944 条全是私聊，判读门要拦的"99% 不需要回的群消息"在大肥鱼这里不存在。现在抄只会多一次 LLM 调用、多一层故障点。

**真要进群时**，抄这四件（其余套餐逻辑不用抄）：

```python
# 1) 拦默认 LLM 的唯一正确姿势：should_call_llm(True)
#    AstrBot 的语义是反的：call_llm=True 表示"不要走默认链路"
#    见 astrbot/core/pipeline/process_stage/stage.py:56-60（not event.call_llm 才调用）
#    绝不能用 stop_event()，那会连命令和其他插件一起终结
# 2) 非 @ 消息要手动置唤醒位，否则原生管线不生成回复
event.is_at_or_wake_command = True
event.is_wake = True
# 3) fail-closed：判读异常 = 判否，并计数；连续 3 次降级成"只回 @"
# 4) 监控期状态机：@ 之后 3 轮内不用再 @，判否扣格，5 分钟空闲关闭
```

判读提示词（`core/core.py:JUDGE_PROMPT`，271 字）有三个可复用的设计：**默认判否**、**给"AI 在本群叫什么"的锚点**、**三态输出 + 示例锚**。输出解析必须严格（只认三种，其余当失败）。

---

## 4. 不建议抄

| 项 | 原因 |
| --- | --- |
| **好感度系统**（跨群按 QQ 记分） | 单主人 + 少量群友。她的关系浓度应该来自 `facts`/`entities`/心情，不是积分。且"每日上限防刷"这种规则对亲密关系是反效果 |
| **公共群记忆**（所有群共用一个日记库） | 与现在的 `scope` 隔离策略反向；大肥鱼连群都还没进 |
| **人格槽位 + 背景篇章库** | `persona.md` 只有 3827 字（≈2.5k token），常驻成本可接受；`chapters`（标题常驻、正文召回）是为"几万字设定集"设计的，对单人角色是过度设计。等 `persona_history` 涨到十几版再说 |
| **判读/压缩走"非思考副本"** | 当前 provider 是 `deepseek-flash`，本身不是思考模型，没有 reasoning token 可省。**哪天换成 reasoner 类模型，这条立刻变成 P0** |
| **四档套餐配置面** | 单人场景不需要 light/full/layered/advanced 四个旋钮；大肥鱼要的是"开/关 + 预算"两个 |
| **`_bill_saved` 的"省了多少"口径** | 代码里是固定常数 `bill_est_reply_tokens`，与注释不符（作者自己的已知问题）。账本只记**实际用量**，别记"估算省下" |

---

## 5. 落地顺序与验收

```
第 1 步（半天）  P0-B 账本先上          → 拿到基线：每轮 input_other / input_cached / 每个 kind 的占比
第 2 步（半天）  P0-A 注入搬家          → 看 input_cached 占比从 ~0 升到多少；顺带看每轮 input 是否下降
第 3 步（1–2 天）P1-C 日记 FTS          → 用 memory_eval.py 的方式加 10 条"按话题回忆日记"的用例
第 4 步（0.5 天）P1-D 压缩纪律          → 断网/杀进程演练：pending 能恢复、退避生效
第 5 步（2 小时）P2-E 分条              → 人工看 20 条微信式观感
```

**开关与回滚**：`injection_mode = "system" | "temp"`（默认 `temp`）。出问题改配置重启即可回到旧行为，不用回滚代码。

**注意不要同时踩的坑**：
- 注入搬家后，`<!-- dafeiyu-memory -->` 标记块不再出现在 system prompt 里，管理页（`dashboard`）如果靠它定位记忆块，要一起改。
- 账本表和 `memory.db` 同库，注意 `_init_db` 的 schema 版本号（现在是 v4），加表要写进迁移脚本 `migrate_memory_v2.py`。

---

## 6. 对照速查（qqmind → 大肥鱼文件）

| qqmind | 作用 | 大肥鱼对应位置 |
| --- | --- | --- |
| `core/budget.py:DailyBudget` | 日账本 + 分账 + 熔断 | 无 → 新增 `dafeiyu_memory` 内 `ledger` 模块 |
| `core/diary.py:DiaryStore` | 三层日记 + FTS5 + 证据链 | `memory.db` 的 `days` 表 + `self/notes/diary/` |
| `core/fts_zh.py` | 中文二字组 FTS | 无 → 新增 40 行 |
| `core/pool.py:CandidatePool` | 攒批 + pending + 退避 | `_summarize`（[main.py:2019](../qq/astrbot/data/plugins/dafeiyu_memory/main.py#L2019)） |
| `core/core.py:JUDGE_PROMPT` | 三态判读提示词 | 无（进群再抄） |
| `core/core.py:split_bubbles` | 宽度感知分条 | `dafeiyu_human/main.py:118` |
| `core/private.py:PrivateSession` | token 预算窗口 + 溢出压日记 | `qq/scripts/trim_conversations.py`（手工脚本） |
| `core/persona_slots.py` | 槽位拼装 system prompt | `self/persona.md` + `inject_memory`（不抄，但"稳定槽位 / 易变槽位"的**划分**正是 P0-A 的前提） |

---

## 7. 一句话总结

**qqmind 把"记忆"当产品做，大肥鱼把"她"当产品做。** 前者的记忆设计不如后者细，但前者对"LLM 调用是要花钱的"这件事有工程纪律——账本、缓存、退避、降级，这四样大肥鱼一样没有。抄这四样，别抄它的角色。

---

## 附：落地记录（2026-11-02）

### 改了什么（按 P0-A → P2-E 顺序）

| 项 | 文件 | 关键点 |
| --- | --- | --- |
| P0-A | `dafeiyu_memory/main.py`（`inject_memory` 结尾 + `_inject_as_temp_part`） | 默认挂 `extra_user_content_parts` + `mark_as_temp()`；`injection_mode=system` 可回滚；按 req 去重防工具循环叠加 |
| P0-B | 新插件 `dafeiyu_ledger/` + `qq/scripts/ledger.py` | `on_llm_response` 记 `reply`；memory 记 `mood/summarize/dream/persona`，proactive 记 `proactive`；`/账单`、日预算熔断（先停心情判断与主动搭话） |
| P1-C | `dafeiyu_memory/main.py`（schema v5）+ `qq/scripts/fts_zh.py` | `days` 加 `title/tags/grams` + `days_fts`（external content + 触发器）；`diary_index()` 常驻 8 行标题；`search_days()` 二字组 BM25；新工具 `recall_diary` |
| P1-D | `dafeiyu_memory/main.py`（`_summarize` 一带） | `pending_summary` 预写 + 续批；失败退避 5→10→20→40→60 分钟；`_salvage_objects` 截断容错；`_parse_summary` 三态（None=重试 / []=成功空 / 列表）；`_fit_batch` 字符预算 |
| P2-E | `dafeiyu_human/main.py` | `_wrap`（34 列宽度、标点优先断点、不切颜文字）+ `_pack`（条数超限先合并）+ `_truncate_cols`（实在太多才截断） |
| 补-1 | `bili/plugin/bili_plugin.py`（`bill_llm`）+ `parts/feed.py` + `parts/report.py` | B站 14 处直接 `provider.text_chat` 全部记账（`bili_comment` / `bili_reply` / `bili_rewrite` / `bili_diary` / `bili_learn` / `bili_feed`），`bill_llm()` 记不上也不影响干活 |
| 补-2 | `dafeiyu_memory/main.py`（`_db()`）+ 全文件替换 + `qq/scripts/mood.py` | 54 处 `with self._conn()` 换成会关连接的 `_db()`；6 处 `cur.rowcount` 挪进块内；`mood.py` 的 `_conn` 改成上下文管理器；另有 3 处裸 `sqlite3.connect` 改用 `closing()` |

### 数据

- `memory.db`：`user_version` 4 → 5；`days` 增 3 列；新增 `days_fts` + 3 个触发器；新增 `pending_summary` 表。旧 11 条日记在启动时自动回填标题/标签/二字组。
- `ledger.db`：新建，`calls(id, ts, day, kind, in_miss, in_hit, out, model, note)`。

### 自测

```
qq\astrbot\.venv\Scripts\python.exe qq\scripts\test_qqmind_borrow.py
```

36 项全过（P0-A 3 / P0-B 6 / P1-C 7 / P1-D 13 / P2-E 6 / 连接释放 1），跑在 `backups/qqmind-selftest/` 的副本上，不动线上记忆。连接释放那项关掉 GC 后再操作，最后要求 `memory.db` 能被改名——证明句柄真的关了，不是靠 GC 兜底。

B站 记账另做了一次一次性验证：把 `ledger.DB_PATH` 指到临时文件，调 `bill_llm("bili_comment", 假响应)`，`calls` 表里出现 `(bili_comment, 800, 1200, 150)`。`python bili/_dev/smoke_loader.py` 仍是 `RESULT: PASS`（98 个 handler 一个不少）。

### 上线要做的

1. 重启 AstrBot（插件改动不重启不生效）。
2. 重启后 `/账单` 看有没有数据；连续聊 20 轮再看「缓存命中」百分比。
3. 如果命中率还是 0：`grep -rn "system_prompt *=" qq/astrbot/data/plugins/` 找还有谁在每轮改 system prompt。

### 已知未做

- 判读门（P2-F）没做：`events` 表 1944 条全是私聊，等她进群再说。
- `bili` 记账只在插件内的 14 处调用点，`bili/scripts/` 下的脚本（`bili_understand.py` 等）本身不调模型，没有遗漏。

### 回滚

| 想退什么 | 怎么做 |
| --- | --- |
| 注入方式 | `dafeiyu_memory` 配置 `injection_mode` 改 `system`，重启 |
| 账本 | 停用 `dafeiyu_ledger`（其他插件只是记不上账，不影响对话） |
| 日记检索 | `days` 新列与 FTS 留着无害；删 `recall_diary` 工具与注入里的目录块即可 |
| 分条 | `dafeiyu_human` 回退到 1.0.0 |
