# 大肥鱼 · QQ 机器人

一个住在机房鱼缸里的蓝白鲸鱼娘。会聊天、会发语音（用《鸣潮》弗洛洛的音色）、
会自己去 B站 看视频、学东西、写日记。

技术栈：**AstrBot 4.29 + NapCat + GPT-SoVITS v4 + Edge（CDP）**

---

## 目录

```
DaFeiYu/
├─ qq/        QQ 机器人与语音（AstrBot / NapCat / GPT-SoVITS）
├─ bili/      B站 功能（脚本 / 插件实现 / 运行状态）
├─ self/      她自己（人设 / 日记 / 记忆库，两个平台共用）
└─ 目录说明.md
```

详细路径说明见 [目录说明.md](目录说明.md)。

---

## 快速开始

依次双击（每个都要等上一步真的起来）：

| 顺序 | 脚本 | 作用 | 端口 |
| --- | --- | --- | --- |
| 1 | `qq\启动新语音.bat` | CosyVoice2 + RVC 语音服务（加载约 20–50 秒） | 9882 |
| 2 | `qq\重启AstrBot.bat` | AstrBot 主程序 + WebUI | 6185 |
| 3 | `qq\启动NapCat.bat` | NapCat + QQ（扫码登录；可能弹 UAC） | 6199 |
| 4 | `qq\启动B站浏览器.bat` | Edge 调试实例（要用 B站 功能时才开） | 9222 |

想一步到位：直接双击 `qq\启动QQ大肥鱼.bat`，它会按 语音 → AstrBot → NapCat 顺序拉起。

三件套都起来后，AstrBot 的 `dafeiyu_voice` 会把语音权重自动切到微调版
（日志里能看到 `已切到微调权重`）。

停机：`qq\停止大肥鱼.bat`

自检：`qq\自检.bat`

---

## qq/ —— QQ 机器人与语音

### AstrBot

- 版本 4.29.1，WebUI：<http://127.0.0.1:6185>（用户名 `astrbot`，密码在 `qq/astrbot/data/cmd_config.json`）
- 默认模型：DeepSeek（`openai_chat_completion(deepseek)`）
- 日志落盘：`qq/astrbot/logs/astrbot.log`

插件（`qq/astrbot/data/plugins/`）：

| 插件 | 作用 |
| --- | --- |
| `dafeiyu_bili` | B站 刷视频/学习/日记（**入口只是加载器，实现见 `bili/plugin/`**） |
| `dafeiyu_memory` | 长期记忆、知识库、人设演进、间隔复习 |
| `dafeiyu_voice` | 按需语音（CosyVoice2+RVC，失败降级 Edge）+ `say_voice` 工具 |
| `dafeiyu_human` | 把长回复拆成几条、模拟打字节奏（按手机屏宽折行，不切颜文字） |
| `dafeiyu_proactive` | 隔 45–150 分钟随机主动搭话（深夜静默） |
| `dafeiyu_ledger` | token 账本：每次调用的真实用量（含缓存命中）、`/账单`、日预算熔断 |
| `dafeiyu_linkreader` | 发链接给她，她自己去读内容 |
| `dafeiyu_learn` | 插件速查、脚手架、重启机器人（需审批） |
| `dafeiyu_phone` | MuMu 模拟器方案，**已停用** |
| `meme_manager` | 表情包管理与语义检索 |
| `astrbot_plugin_parser` | 第三方链接解析 |

### NapCat

- QQ 号 `1647881238`（大肥鱼），主人 QQ `2868452967`
- OneBot v11 反向 WS：`ws://127.0.0.1:6199/ws`

### 语音（默认：CosyVoice2 + RVC）

- **GPT-SoVITS 已于 2026-10-26 删除**（换成 CosyVoice2 + RVC），下表是它当年的配置，留作记录
  - 27.2 分钟游戏原声、8 epoch LoRA，听感比原版 v4 更稳
  - `tts_infer.yaml` 已直接指向它，甚至不用 AstrBot 再切一次
- 参考库：`qq/voice_refs/lib/`，82 条（全部无 BGM）

| 情绪桶 | 条数 |
| --- | --- |
| calm | 56 |
| question | 10 |
| warm | 7 |
| serious / bright / cold | 各 3 |

- 合成流水线：**口语化改写 → 按标点分段 → 逐段合成 → 插停顿 → 后期处理**（淡入淡出、句尾降调、轻底噪）
- 入口：`/试听`（管理员），或让她调 `say_voice` 工具

### 新语音：CosyVoice2 说话 + RVC 换声（当前默认）

老方案（GPT-SoVITS）的语气完全来自参考音频，参考里没有的语气就说不出，所以被替换掉了。新方案把两件事分开：

```
CosyVoice2  负责「怎么说」——由模型生成语气，可以下指令
RVC         负责「谁的嗓音」——换成弗洛洛的音色
```

| 项目 | 位置 / 说明 |
| --- | --- |
| 启动 | 双击 `qq\启动新语音.bat`（端口 **9882**） |
| 模型 | `qq/cosyvoice/models/CosyVoice2-0.5B`（Fun-CosyVoice2-0.5B，3.79GB） |
| 源码 | `qq/cosyvoice/repo`（含 third_party/Matcha-TTS） |
| 服务 | `qq/scripts/voice_service.py`：`/health`、`/tts`（text + ref + ref_text + pitch + rvc） |
| RVC 常驻进程 | `qq/scripts/rvc_worker.py`（模型只加载一次，逐句转换） |
| 插件 | `dafeiyu_voice` 自动优先走 9882，服务不在就退回 Edge TTS |

**语气不用 instruct（重要）**：CosyVoice2 的 `instruct2` 会把指令当参考文本，
模型经常把指令本身念出来（“用轻快的语气说…”会出现在语音里）。
所以现在语气完全靠**换参考音频**：插件按 tone 从参考库里挑对应情绪的片段，
连同它的文本一起发给服务，服务只调 `inference_zero_shot`。

```
sarcastic/cold → 参考库 cold 那条
warm/gentle    → warm
bright/excited → bright
serious        → serious
calm           → calm
```

（旧的 `MOOD_INSTRUCT` / `TONE_INSTRUCT` 文案还留在插件里，但已不参与 CosyVoice 合成。）

### 自动语气（模型自己标 tone）

光靠文本猜情绪不准，所以让模型自己在回复末尾标一个语气：

```
插件在 system prompt 末尾加一句：
  回复最后另起一行写 [[tone:sarcastic]]，可选
  calm / sarcastic / coquettish / tired / excited / gentle / annoyed / serious

模型输出 → 插件把 [[tone:xxx]] 从正文里摘掉 → 按 tone 选参考音频合成
```

| tone | 选的参考桶 |
| --- | --- |
| sarcastic / annoyed / tired | cold |
| coquettish / gentle | warm |
| excited | bright |
| serious | serious |
| calm | calm |

- 标记只用于内部，**不会发到 QQ**
- 模型没标就退回按文本猜（原来的 `pick_mood`）
- 不额外调用模型，零成本

语气还会写进记忆库，供心情和日记使用：

```
tone_log(ts, tone, text)       ← dafeiyu_voice 每次发语音时记一条（最多留 500 条）
  ↓
dafeiyu_memory  _recent_tone()  最近 60 分钟说过什么语气
  → 拼进心情提示：「（刚才那句话说得有点嘲讽）」
  ↓
dafeiyu_bili   _tone_of_day()   日报生成时统计「那天说话的语气：嘲讽×3、温柔×2」
```

实测延迟（3060 6GB，fp32，服务已就绪）：

```
加载模型   15–50s（启动时一次性，随后预热 + 预启动 RVC worker）
每句       10–25s（TTS 6–17s + RVC 3–7s）
```

> 比旧的 GPT-SoVITS 慢（旧方案一句 4–13 秒）。慢在 CosyVoice 的 LLM 解码。
> 想快可以换 CosyVoice2-0.5B，或把长句拆短。
> 不想用新语音：把 `dafeiyu_voice` 配置里的 `use_cosyvoice` 设成 false，会退回 AstrBot 的 Edge TTS（旧语音已删除，回不去了）。

**RVC 跑在 CPU 还是 GPU**：

```
默认：RVC 走 CPU（只留 CosyVoice 一个 CUDA 上下文，主机内存/页面文件压力小）
想快：启动前设 RVC_GPU=1，让 RVC 也上 GPU（显存/内存要够，否则会退化成不换声）
```

**起不来 / 报错对照**：

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `ONNXRuntimeError ... bad allocation` | 显存被别的语音实例占着 | 关掉所有旧语音窗口再启动；ONNX 已改走 CPU，新版不会再这样 |
| `DefaultCPUAllocator: not enough memory` | 主机内存不够（同时开太多东西） | 关掉不用的窗口；RVC worker 失败会自动退回“只 TTS 不换声”，不会 500 |
| `[voice] 换声失败，返回未换声的音频` | RVC 起不来（显存/内存紧） | 声音照发，只是没做 RVC 二次换色；日志里有 `rvc-worker.err` 可查 |
| `'xxx' 不是内部或外部命令`（bat 首行） | bat 换行/编码不对 | 已改为 CRLF + 英文提示 |
| `synthesis text 你好。 too short than prompt text` | 预热句太短 | 正常，可忽略 |

### 已知问题（2026-10-26，停在这一版）

这套“CosyVoice2 说话 + RVC 换声”已经能日常用，但有几处**模型层面**的毛病没根治：

| 问题 | 严重程度 | 说明 |
| --- | --- | --- |
| 情绪指令偶尔被念进正文 | 中 | `instruct2` 把指令当参考文本；已加结束标记 `<|endofprompt|>`、时长校验、DTW 模板比对三道防线，概率压到约 1/10，但压不到 0 |
| 模型很少主动标 `[[tone:xxx]]` | 中 | 实测聊天里 `tone_log` 长期为 0 行，情绪主要靠插件里的关键词兜底（`infer_tone`）才偶尔触发 |
| 首句偶发轻微杂音 | 低 | 已做句首裁剪、过零对齐、20ms 前置静音，仍偶发 |
| 长句偶发重复/拖长 | 低 | 时长校验会重试；日志里能看到 `6.08s / 3.21s` 这类记录 |

**没有继续调的原因**：这三条都是 `instruct2` 的架构缺陷（指令与正文共用参考文本通道），
外围补丁只能压概率。真想解决要换**指令和正文解耦**的模型（IndexTTS2 之类），而不是继续加补丁。

**随时可切换的开关**：

| 想改什么 | 改哪里 |
| --- | --- |
| 关掉情绪指令（更稳） | `dafeiyu_voice` 里 `cosy_tone_mode = "off"` |
| 退回 Edge TTS | `dafeiyu_voice` 里 `use_cosyvoice = false` |
| 换模型 | `voice_service.py --model <目录>` |
| 换参考音频 | `python qq/scripts/set_voice_ref.py <文件名>` |
| RVC 换回 GPU | 启动前 `set RVC_GPU=1` |
| 单条试听某情绪 | `/试听 嘲讽`、`/试听 撒娇`、`/试听 疲惫` |

调试产物：`qq/cosyvoice/tmp/leak_scores.log`（指令相似度与时长，校准用）、
`qq/cosyvoice/tmp/rvc-worker.err`（RVC 失败原因）。

### 换声 / 唱歌（RVC）

语音模型只会「说」，不会「唱」。唱歌走 RVC：拿一段干声（清唱、歌曲人声、别人的语音），换成弗洛洛的音色。

| 项目 | 位置 |
| --- | --- |
| 训练环境 | `qq/rvc/.venv310`（Python 3.10 + torch 2.9.1+cu126） |
| RVC 源码 | `qq/rvc/repo`（RVC-Project WebUI，codeload 下载） |
| 训练集 | `qq/rvc/dataset/fururu32`（320 条 32k 切片，25 分钟） |
| 实验目录 | `qq/rvc/repo/logs/fururu32` |
| 权重 | `qq/rvc/repo/assets/weights/fururu32.pth`（e100，54MB） |
| 索引 | `qq/rvc/repo/assets/indices/fururu32_*.index`（130MB） |

训练（中断可重跑，脚本会复用已有特征）：

```bash
python qq/scripts/train_rvc.py pre     # 预处理 + f0 + hubert
python qq/scripts/train_rvc.py train   # 100 epoch，每 25 存一次
python qq/scripts/rvc_build_index.py   # faiss 索引
```

换声：

```bash
python qq/scripts/rvc_convert.py 输入.wav 输出.wav --pitch 0
```

QQ 里用（管理员）：

```
回复一条语音/音频 → /换声       换音色，音高不变
回复歌曲人声     → /换声 3     升 3 个半音（女声常用）
/换声状态                      看模型在不在
```

> 训练在 6GB 显存上跑 batch 4，占 5.4GB；训练期间别开语音服务，会 OOM。
> 已训完 100 epoch（约 2 小时）。对比样本在 `qq/rvc/tmp/`：
> `cmp-source.wav`（原声）、`cmp-e25.wav`、`cmp-e50.wav`、`cmp-e100.wav`、`cmp-e100-pitch3.wav`
> 换声插件 `dafeiyu_rvc` 已就位，**重启 AstrBot 后生效**。

---

## bili/ —— B站 功能

代码、插件实现、运行状态都在这里；AstrBot 侧只留一个加载器。

| 路径 | 内容 |
| --- | --- |
| `bili/scripts/bili_api.py` | 直接调接口（点赞/收藏/评论/动态、WBI 签名） |
| `bili/scripts/bili_web.py` | 走 Edge（CDP）：刷推荐流、界面发评论 |
| `bili/scripts/bili_understand.py` | 看懂视频：字幕/弹幕/热评/简介 + 抽帧看画面（videoshot 拼图） |
| `bili/scripts/bili_style.py` | 八股句检测与改写提示 |
| `bili/scripts/bili_sticker.py` | 大肥鱼表情包（评论用 PNG，动态用 GIF） |
| `bili/plugin/bili_plugin.py` | 插件入口：生命周期、session 循环、主动搭话、回复巡检 |
| `bili/plugin/parts/` | 分片：`report` 日报/日记、`feed` 选片、`commands` 命令、`write` 风控、`store` 配置与记忆库 |
| `bili/_dev/` | 一次性探针（`probe_*` / `test_*`）与 `smoke_loader.py` 加载冒烟测试 |

> `parts/` 不是被 import 的，而是由 `bili_plugin.py` 用 exec 拼进同一命名空间。
> 原因：AstrBot 按 `handler.__module__` 找插件，import 子模块会让命令静默失效。
> 部署时 `parts/` 必须跟入口文件一起走；改完跑 `python bili/_dev/smoke_loader.py`。

### 当前状态：只读

```
read_only            = true
write_frozen_until   = 2026-10-30 18:34
```

原因：账号「爱乱跑的大肥鱼」触发过 B站 强制实名核验，登录态失效。
在完成实名并重新登录之前：

- ✅ 能看视频、学知识、写本子
- ❌ 不评论、不点赞、不收藏、不发动态、不回复

解冻后仍然限速：**评论至少隔 90 分钟、每天最多 3 条、不再 @ 主人**。

### 三种刷法：多源发现 / 推荐流 / 关键词

```
默认：多源发现（公共接口，不依赖账号画像）
      热门 / 分区排行榜（20 个分区随机） / 入站必刷 / 相关推荐 / 主题搜索
推荐流：仍然保留，但权重降到 30%（feed_probability 可调，设 0 = 完全不用）
关键词模式：只刷指定关键词相关（/关键词 开 之后生效）
```

为什么要加多源发现：推荐流是按账号画像推的，**同一个号刷久了题材会收窄**；
公共接口（`popular` / `ranking` / `precious` / `archive/related`）不带 cookie 也能用，
题材比推荐流宽得多。

| 指令 | 作用 |
| --- | --- |
| `/发现流` | 看当前状态（概率 / 最近题材 / 关键词池） |
| `/发现流 开` / `/发现流 关` | 开关多源发现 |
| `/发现流 概率 0.6` | 每轮走发现流的概率 |
| `/发现流 搜索 0.3` | 主题搜索（关键词池 + 她学到的兴趣）的概率 |
| `/发现流 关键词 查看 / 添加 纪录片 / 设置 a,b` | 管理搜索用的主题词池 |
| `/发现流 清空题材` | 清掉“最近题材”记录（重新开始） |
| `/关键词` … | 老的关键词模式，仍然可用 |

**题材去重**：`diversity_window`（默认 3）保证最近 3 个题材不重复；
发现结果里有资讯/热点/日常会被跳过，标题命中 `discover_block_words`（政治、战争等）也跳过，
避免她跑去评论时事。

想彻底不用自己的账号画像：

```
/发现流 概率 1        （发现流优先）
再把 config.json 的 feed_probability 改成 0
```

修改后下次轮到选片就生效，不用重启。

关键词模式下会先按词搜索；搜不到新视频自动退回下一路，不会卡住。

### 第六路：抽帧看画面

文字五路（简介/标签/字幕/弹幕/热评）看不懂"没字幕的视频"，所以补了一路画面：

```
B站 videoshot 接口 → 一张 10×10 缩略图雪碧图（不下载视频、不依赖 ffmpeg）
  → 均匀挑 12 格 → 拼成 4×3、每格 720px 的联络表
  → 存 bili/frames/<bvid>/montage.jpg
  → 发评论时一起给模型；模型不支持图片就只留一句文字，评论照发
```

| 想做什么 | 怎么做 |
| --- | --- |
| 关掉抽帧（省一次请求） | 配置里 `use_frames = false` |
| 单跑看文字五路 | `python bili/scripts/bili_understand.py BV1xx --no-frames` |
| 没字幕轨、画面有硬字幕 | 加 `--substrip`：把底部字幕带按时间拼成一张，整片台词一张图读完 |

- 模型第一次报"看不了图"会自动退回纯文字，之后本次运行不再试（不会每轮都失败一次）
- 拼图按 bvid 缓存，只留最近 200 条；`bili/frames/` 不入库
- 缩略图每格只有 480 宽，`--substrip` 的字偏糊，够认出"这句在说什么"，逐句台词仍需人工看

### 看她看主人的收藏

她想更了解主人，可以主动申请看你收藏过的视频：

```
她：request_owner_favs（工具）→ 给你发一条申请
你：/同意收藏 或 /收藏 开   → 开启
    /驳回收藏 或 /收藏 关   → 拒绝/关闭
/收藏 列表                  → 看开启后的前 10 条
```

开启后：

- 她能读你**公开收藏夹**里最近收藏的视频（只读，不会动你的收藏夹）
- 刷视频时有 20% 概率从你收藏里挑一个看
- 聊天里她可以调 `see_owner_favs` 翻你的收藏，用来找话题

> **前提**：B站 的收藏夹默认可能是私密的。要在「收藏夹 → 管理 → 公开」设为公开，
> 否则接口只会返回「没有公开收藏夹」。她的登录态是你这个号（大肥鱼），读不到你的私密收藏。

### 准备浏览器

1. `启动B站浏览器.bat`（独立 profile：`%LOCALAPPDATA%\DaFeiYu\bili_profile`）
2. 第一次要扫码登录
3. 登录态会存进 profile，之后复用

---

## self/ —— 她自己

| 路径 | 内容 |
| --- | --- |
| `self/persona.md` | 人设原文（唯一主文件） |
| `self/persona_history/` | 人设历史（改一次存一份） |
| `self/notes/YYYY-MM-DD.md` | 每日本子：看了什么 + 学习简报 |
| `self/notes/diary/YYYY-MM-DD.md` | 日记（一天一个文件） |
| `self/memory/memory.db` | 记忆库 |

记忆库表：

| 表 | 内容 |
| --- | --- |
| `facts` | 零散事实（她记得的事） |
| `events` | 经历流水（刷过什么、聊过什么），**只留 120 天** |
| `days` | 一天一条的日汇总（那天的日记 + 数据），**永久保留** |
| `knowledge` | 结构化知识（带间隔复习：1/3/7/30 天） |
| `prefs` | 口味偏好（话题 → 分数） |
| `self_profile` | 自我设定（语气、喜好、称呼、主动程度） |
| `persona_proposals` | 人设修改提案（要主人点头） |
| `drafts` | 只读期攒的评论草稿 |
| `pending` | 待处理的回复 |
| `mood_state` / `mood_emotion` / `mood_log` | 心情：当前值、七根情绪、变化时间线 |

### 花多少钱，现在看得见（2026-11-02 改）

- **注入搬家**：记忆 / 心情 / 日记目录不再拼进 `system_prompt`，改成每轮挂在用户消息后面的
  **临时 part**（`extra_user_content_parts` + `mark_as_temp`）。system prompt 和对话历史因此逐字不变，
  DeepSeek 的前缀缓存才命中（命中价约未命中的 1/10）。
  想退回老做法：`dafeiyu_memory` 配置里 `injection_mode` 改成 `system`，重启 AstrBot。
- **账本**：聊天 / 心情 / 提炼 / 梦 / 主动搭话 / B站（评论、日记、打分、回复、学知识）的真实用量都记进
  `self/memory/ledger.db`；`/账单` 看今日分用途、最近 7 天、缓存命中率（命中率接近 0 就说明哪里又在改 system prompt）。
- **预算**：`/账单 预算 300000`（0 = 不限）。烧完先停心情判断和主动搭话，**聊天本身不拦**。
- **日记三层**：`days` 表补了标题 / 标签 / 二字组索引，日记目录（最近 8 天标题）常驻注入；
  她可以调 `recall_diary` 按关键词翻，问到日期再用 `recall_day` 看全文。

### 记忆会淡忘

每条事实有「鲜活度」，越久越难被想起来（**不删除**）：

```
相关度 = IDF 加权的 2-gram 覆盖率（事实正文 + 事实键）
召回分 = 相关度 × 0.55 + 鲜活度 × 0.20 + 重要度 × 0.15 + 钉住 × 0.10
相关度 < 0.06 不注入；一次最多 8 条 / 600 字
```

- **候选分层**：`chat` / `约定.*` 全量参与；`diary`、`learn`、`self` 不进事实召回
  （日记单独注入；B 站知识只走 `knowledge`；`self` 是人设镜像，`persona.md` 已经常驻）
- 长期事实（`pinned` / 重要度 ≥ 0.9）走「【你记牢的】」单独注入；事实本身仍按时间淡，但不会因为一阵子没聊到就消失
- 知识衰减更慢（半衰期 60 天），检索时同时看相关度和新鲜度
- 同一件事可以带「事实键」（`主人.生日`），同键只留最新一条，旧的标成失效但保留
  （`valid_to` / `superseded_by`）
- 被想起会更新 `last_recall_ts`，越用越牢：`recall_count` 每多一次，半衰期加 35%，最多拉到 3.8 倍；
  `/记忆 统计` 看被想起最多的事。`/忘记` 的进回收站，不是物理删除。

### 记忆怎么改 / 怎么测

```
/记忆                     看最近记得的事（带编号）
/记忆 搜索 关键词          按相关度翻，显示分数
/记忆 历史 2026-10-25     看那天有效的事实（双时态）
/记忆 统计                看被想起最多的事
/记忆 回收站              看被忘记的
/忘记 12                  软删除一条
/恢复 12                  从回收站捡回来
/故事                     看「我们的故事」
/补梦 2026-10-31          手动补某天的梦
/实体 火羽                 看实体卡
/图谱                     看实体关系文字版
```

召回评测（跑在 `memory.db` 副本上，不会改线上记忆）：

```
qq\astrbot\.venv\Scripts\python.exe qq\scripts\memory_eval.py
qq\astrbot\.venv\Scripts\python.exe qq\scripts\memory_eval.py --strict
```

评估集：`self/memory/eval.jsonl`（当前 24 条正例 + 8 条负例）。
P0 自测：recall@1 83.3%、recall@3 100%、负例通过率 100%（样本小，会继续加）。

### 语义检索（可选，P1）

- 复用 AstrBot 的 **Embedding Provider**（模型提供商 → 嵌入），不自己起服务；
- 后台每 5 分钟给关系事实补向量（`fact_vectors`），查询时和词法分数融合；
- 没有配置 Embedding Provider 就自动退回纯词法，不报错；
- **隐私**：远程 embedding 会把记忆文本发给服务方；介意就在插件配置里关 `semantic_memory`，
  或改用 Ollama 本地嵌入。插件配置项：`semantic_memory`、`embedding_provider_id`。

### 实体卡 / 00:30 的梦 / 故事（P1）

- 种子实体卡：主人、大肥鱼、火羽、鸣潮、B 站、B 站号、Java；事实写入时自动关联（`fact_entities`）；
  聊天命中别名时注入该实体的摘要。
- 每天 00:30 之后（启动晚了会补）把昨天的日记 + 经历压成 3-5 条第一人称叙事（`narratives`），
  顺便更新实体卡摘要；`milestone` 标记「第一次/答应/和好」这种节点。
- 叙事会以「【我们的故事】」注入私聊；群聊不注入。
- `/故事` 看故事线，`/补梦 2026-10-31` 手动补某天，`/实体 火羽` 看实体卡。

### 双时态 / 关系图 / 管理页（P2）

- **双时态**：事实有 `valid_from` / `valid_to`，同键更新时旧版本保留；`/记忆 历史 2026-10-25`
  看那天有效的事实，`/记忆 历史 10.25 火羽` 按当时状态搜。
- **轻量关系图**：实体为点，同一件事里一起出现为边；`/图谱` 看文字版，
  插件视图 → 记忆面板 → 关系图看 SVG。
- **管理页**：AstrBot WebUI → 插件 → 大肥鱼的长期记忆 → 视图 → `dashboard`：
  搜索、忘记/恢复、改实体摘要、补梦、看关系图。操作都走 `dafeiyu_memory` 自己的 API。

### 原始事件只留 120 天，日汇总永久

```
events   最近 120 天（约 4 万条），问"前天你看了啥"这种细节靠它
days     每天 00:00 写完日记顺手写一条，一天一条，永久
         正文 = 那天的日记 +（看了 N 个视频，留了 M 条评论，聊了 K 句）
```

问到具体日期（"10.22 你干了什么""昨天呢""10月22日"）时：

- 注入阶段先把那天的 `days` 顶到上下文最前面，再附 3 条原始事件
- 她也可以自己调 `recall_day` 工具去翻某一天（参数写 `2026-10-22` / `10.22` / `昨天` 都行）

补历史：`python qq/scripts/backfill_days.py`（按 `self/notes/diary/*.md` 回填，已有的覆盖）

### 心情（会回落，不是摆设）

```
心情值 0–100，基线 70，半衰期 3 小时
七根情绪：开心 / 踏实 / 甜蜜 / 心疼 / 担心 / 难过 / 吃醋（半衰期 90 分钟）
每轮聊完 → 一次很短的小调用判断涨跌 → 置信度够才记录
```

- 判断口径：心情下降只能因为**心疼/担心/她自己难过**，不会因为“你惹她生气”
- **一次变化只说一次**：注入一句「此刻的心情」，不重复洗脑
- 低置信度的判断只留痕，不进对话
- B站 撞风控、连续刷失败也会让她有点烦（`-4` 左右），不是纯聊天的玩具
- 日记生成时会带上那一天的心情曲线

### 每天 00:00 写前一天的日记与简报

```
00:00:30  取前一天的知识 + 经历
          → 两本日记（给主人 / 给自己）→ self/notes/diary/YYYY-MM-DD.md
          → 学习简报 → self/notes/YYYY-MM-DD.md
```

- AstrBot 启动时会先补写昨天缺的那份（半夜关机的兜底）
- 手动补：`/补日报 2026-10-23`
- 手动看：`/日记 2026-10-23`、`/笔记 2026-10-23`

---

## 常用指令

| 分类 | 指令 |
| --- | --- |
| B站 | `/刷b站` `/停` `/发现流` `/笔记 [日期]` `/日记 [日期]` `/补日报 [日期]` `/草稿` `/清草稿` |
| B站模式 | `/关键词` `/关键词 开｜关` `/关键词 添加 xx` |
| 收藏 | `/收藏 开｜关｜列表`、`/同意收藏`、`/驳回收藏` |
| 学习 | `/学到什么` `/学到什么 历史` `/纠正知识` `/删知识` `/整理知识` |
| 人设 | `/人设` `/待审人设` `/同意 [编号]` `/驳回 编号` `/反思人设` `/反思` |
| 语音 | `/试听` `/试听 warm` |
| 换声 | `/换声`（回复音频）`/换声 3`（升调）`/换声状态` |
| 记忆 | `/记住 内容`、`/记住 键::内容`、`/记忆 搜索 xx`、`/记忆 历史 10.25`、`/记忆 统计`、`/记忆 回收站`、`/忘记 编号`、`/恢复 编号`、`/故事`、`/补梦 [日期]`、`/实体 [名字]`、`/图谱`、`/教她 内容`、`/复习`、`/复习计划` |
| 心情 | `/心情`、`/心情 历史` |
| 成本 | `/账单`、`/账单 预算 300000`（0 = 不限） |
| 插件 | `/学写插件` `/我的插件` `/重启机器人` `/确认重启` `/取消重启` |
| 安全 | `/冻结 7` `/解冻` |

> 「键」用来给同一件事去重：`/记住 主人.生日::10月20日`，以后再记同一个键会替换旧的。

### 主动搭话按电价走

```
普通时段：45–150 分钟随机
便宜时段（00:30–08:30，DeepSeek 错峰）：30–80 分钟
夜间 1:00–8:00 仍然静默（CHEAP_QUIET_OVERRIDE=true 可放开）
```

参数在 `qq/astrbot/data/plugins/dafeiyu_proactive/main.py` 顶部。

> 管理员指令（B站、语音、重启）只有主人 QQ 能用。

---

## 维护脚本（`qq/scripts/`）

| 脚本 | 用途 |
| --- | --- |
| `selfcheck.py` | 环境自检（`自检.bat` 调它） |
| `notes.py` | 本子读写（`self/notes`） |
| `voice_service.py` / `rvc_worker.py` | 新语音服务与 RVC 常驻进程 |
| `cosyvoice_tts.py` / `rvc_convert.py` | 单句合成 / 单次换声的命令行入口 |
| `set_voice_ref.py` | 换 CosyVoice 的参考音频 |
| `prune_refs.py` | 参考库清理（去掉带 BGM 的旧参考） |
| `trim_conversations.py` | 清理过长的对话上下文 |
| `backfill_days.py` | 按 `self/notes/diary/*.md` 回填 `days` 日汇总（`--dry` 只看不写） |
| `memory_eval.py` | 记忆召回评测（`--strict`；跑在 `memory.db` 副本上） |
| `migrate_memory_v2.py` | 把 `memory.db` 迁到 v2/v3/v4/v5（补列/建表/回填；启动时插件也会自动做） |
| `ledger.py` | token 账本（`self/memory/ledger.db`）：记账、按天/用途汇总、日预算熔断 |
| `fts_zh.py` | 中文二字组 FTS：给日记做零依赖关键词检索 |
| `test_memory_p0.py` | P0 记忆自测：同键去重、软删除/恢复、空查询不注入 |
| `test_qqmind_borrow.py` | 本轮改造自测：注入临时 part、账本、日记检索、提炼容错、分条 |

> `ft_*.py`、`backup_voice.py`、`asr_*.py`、`build_ref_lib_*.py` 是 GPT-SoVITS 时代的工具，
> 依赖已删除的 `qq/gsvi` 环境，**现在跑不起来**，只作历史记录保留。

B站 相关脚本都在 `bili/scripts/`。

---

## 环境要求

| 项目 | 要求 |
| --- | --- |
| 系统 | Windows 10 / 11 |
| Python | AstrBot 自带 venv（3.12），RVC/CosyVoice 共用 `qq/rvc/.venv310` |
| 显卡 | RTX 3060 Laptop 6GB（微调峰值约 5.9GB） |
| 磁盘 | `qq/` 约 22GB（模型 + 语音素材为主） |
| 浏览器 | Microsoft Edge（CDP 调试用） |
| 其他 | QQ 客户端（NapCat 注入） |

---

## 注意事项

### B站 账号

账号曾触发强制实名核验。**只有账号本人能实名**；
完成之前所有写操作保持冻结，只做只读学习。

### 语音版权

弗洛洛的音色来自 CV 张琦。本项目的克隆**仅供个人使用**，
不要用于商业或公开发布。

### 隐私

- 记忆库、人设、日记都在本机 `self/` 下
- NapCat 和 AstrBot 只监听 `127.0.0.1`
- B站 登录态在 Edge profile 里，不要把这个目录分享出去

### 不要做的事

- 不要同时开两个 AstrBot（会抢锁）
- 不要手动删 `self/memory/memory.db`（她的记忆）
- 不要改 `bili/plugin/` 里的路径前缀（依赖 `self/` 与 `qq/` 的相对关系）
- 不要把 `bili/plugin/parts/` 改成 import，也不要给里面的 mixin 改名：exec 分片靠「同一命名空间」维持 handler 绑定，改了会让所有命令静默失效（改完跑 `python bili/_dev/smoke_loader.py`）
- 重启脚本改了插件后必须重启 AstrBot 才生效

---

## 版本

| 组件 | 版本 |
| --- | --- |
| AstrBot | 4.29.1 |
| NapCat | 4.18.38（QQ 9.9.33-52230） |
| dafeiyu_memory | 1.4.1（分层召回 / 时效事实 / 语义检索 / 实体卡 / 00:30 梦 / 双时态 / 关系图 / 管理页 / 日记三层 + 提炼退避 / 连接用完即关） |
| dafeiyu_human | 1.1.0（宽度感知分条、颜文字不断行、超长截断） |
| dafeiyu_bili | 1.0.1（B站 调用进账本） |
| dafeiyu_ledger | 1.0.0（token 账本 + 预算熔断） |
| GPT-SoVITS | v4（LoRA 微调 `fururu_e8`） |
| 参考库 | 82 条 |

最后整理：2026-11-02（成本与检索：注入改临时 part、token 账本与预算、日记三层 + 二字组检索、提炼退避、分条宽度感知；见 `docs/qqmind-借鉴评估.md`）
