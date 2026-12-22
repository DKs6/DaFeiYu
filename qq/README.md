# QQ 大肥鱼 · AstrBot + NapCat 部署

按 B 站 [《10分钟教会你如何用 AstrBot+NapCat 本地部署一个属于自己的 QQ 大肥鱼》](https://www.bilibili.com/video/BV1pMJv6WEmr)
（UP：冬尼cold）复刻的一套东西，装在本机 `DaFeiYu\qq\` 里，跟原来的桌宠、B 站模块互不干扰。

```
QQ 客户端（本机 QQ 9.9.33）
   └─ NapCat 4.18.38（注入 QQ，转成 OneBot v11 协议）
        └─ 反向 WebSocket ws://127.0.0.1:6199/ws
             └─ AstrBot 4.29.1（人格「大肥鱼」+ DeepSeek）
                  └─ 群里 @ 它 / 私聊 → 回复
```

| 组件 | 版本 | 位置 |
| --- | --- | --- |
| AstrBot | 4.29.1（Python 3.12.15） | `qq\astrbot\`（`.venv` + `data`） |
| NapCat Shell | 4.18.38 | `qq\napcat\` |
| QQ | 9.9.33-52230 | `C:\Program Files\Tencent\QQNT` |
| 控制台 | <http://127.0.0.1:6185> | `astrbot` / `DaFeiYu2026` |
| 反向 WS | `127.0.0.1:6199` | AstrBot 监听，NapCat 主动连 |

---

## 一、现在就差两步

### 1. 填 DeepSeek API Key

双击 **`设置APIKey.bat`**，粘贴 `sk-` 开头的 Key（在 <https://platform.deepseek.com/api_keys> 创建）。
脚本会写进 `astrbot\data\cmd_config.json` 的 `provider_sources`，并把 provider 打开。

不想用脚本：控制台 → 服务商 → DeepSeek → 填 Key / 模型 `deepseek-flash`。

> Key 只存在本机这个文件里；别提交、别发群里。

### 2. 登录 QQ（顺便把 QQ 修好）

**现在这台机器的 QQ 是坏的**：今天 18:12 它自己热更新到 9.9.36 之后，启动就崩在
`QQNT.dll`（异常码 `0x80000003`）；已经换成 NapCat 对应的 9.9.33，但仍然弹
「文件已损坏，请重新安装QQ」。所以先：

1. 双击 **`修复QQ.bat`** → UAC 点“是” → 用管理员身份把 `downloads\QQ_9.9.33_x64.exe` 重装一遍；
2. 双击 **`启动QQ大肥鱼.bat`**；
3. QQ 登录窗出来 → **小号扫码登录**；
4. 登录后 NapCat 会自动连上 AstrBot（`napcat\config\onebot11.json` 里已经写好了反向 WS），
   控制台日志出现 `aiocqhttp(OneBot v11) 适配器已连接` 就通了；
5. 在群里 @ 大肥鱼，或者私聊它。

> 一定要用小号。第三方协议端属于非官方客户端，主号有风控风险。

---

## 二、日常使用

| 想干什么 | 双击 |
| --- | --- |
| 启动（AstrBot + NapCat + QQ + 打开控制台） | `启动QQ大肥鱼.bat` |
| 全部停掉 | `停止大肥鱼.bat` |
| 改 API Key | `设置APIKey.bat` |
| 检查哪一步没通 | `自检.bat` |
| QQ 报「文件已损坏」 | `修复QQ.bat` |

**改人格**：控制台 → 人格 → `dafeiyu`，或者直接改 `..\self\persona.md` 后跑
`astrbot\.venv\Scripts\python.exe scripts\configure_astrbot.py`（会重新入库）。

**群聊策略**（`data\cmd_config.json`）：

- `provider_ltm_settings.active_reply.possibility_reply`（默认 `0.12`）：群里没人叫它时随机接话的概率，嫌吵就调小或设 `enable=false`；
- `platform_settings.enable_id_white_list`：改成 `true` 并往 `id_whitelist` 里填群号，就只在这些群说话；
- `provider_settings.streaming_response`：流式回复，QQ 上建议保持 `true`。

**换模型**：控制台 → 服务商，或 `configure_astrbot.py --model deepseek-v4-pro`。

---

## 二·五、扩展功能（语音 / 表情 / B站）

### 语音（弗洛洛音色 · GPT-SoVITS 克隆）

- **音色是真克隆的**：本地跑 GPT-SoVITS v2（`gsvi\`，CUDA 版 torch + 3060），
  参考音频取自 B 站 [BV1Js8Tz5EyX](https://www.bilibili.com/video/BV1Js8Tz5EyX) 的弗洛洛语音合集，
  切的是 65–73 秒那段（"用双手的起落去掌控乐曲的间距、力度的平衡，将音符转为我想要的声音"），
  存成 `gsvi\ref\refC.wav`（32 kHz 单声道，8 秒），零样本推理，不用训练。
  备选：`refD.wav`（240s 处，"人是活在安全之下的生物…"）、`gsvi\ref\phrolova.wav`（电台独白）。
- 服务：`启动弗洛洛语音.bat` → `api_v2.py` 监听 `127.0.0.1:9880`，加载模型约 40–60 秒。
  `启动QQ大肥鱼.bat` 会**先起它再起 AstrBot**；`重启AstrBot.bat` 只重启 AstrBot，不动它。
- 调用链：插件 `dafeiyu_voice` 在回复发出前 POST `/tts` 拿 wav → 塞成 `Record` 段 →
  NapCat 转 silk 发出去。GSVI 没起来时自动退回 Edge TTS（晓晓），保证还有声音。
- 内置的"按概率发语音"已关掉（`provider_tts_settings.trigger_probability = 0`），
  避免一半弗洛洛一半晓晓；现在只有**用户明确说"发语音"**时才出声。
- **模型：GPT-SoVITS v4**（`tts_infer.yaml` 的 `custom` 段）：
  `s1v3.ckpt`（GPT）+ `gsv-v4-pretrained/s2Gv4.pth`（SoVITS）+ `vocoder.pth`。
  v4 的韵律比 v2 强不少。踩过的坑：hf-mirror 429、分块下载把 `s2Gv4.pth` 写坏
  （`PytorchStreamReader failed reading zip archive`），最后从 ModelScope 顺序下载才完整
  （`scripts\dl_simple.py`）。
- **语音模式**（`data\plugin_data\dafeiyu_voice\mode.json`）：
  - `"mode": "sometimes"`（默认）：文字为主，`probability`（默认 0.15）概率转语音；
  - `"mode": "always"`：每条回复都合成语音，文字被语音替换；
  - `"mode": "keyword"`：只在你说"发语音/说句话"时说话；
  - `"mode": "off"`：完全不出声。
  分条和语音共用同一个随机决定（`event._dafeiyu_speak`），不会出现"拆了条又整段念"。
  GSVI 连不上时静默 60 秒（不阻塞每条回复），期间只发文字。
- **后端：网页版（Edge），不再用模拟器**：
  - 先双击 `启动B站浏览器.bat`（Edge + `--remote-debugging-port=9222`，
    登录态存在 `%LOCALAPPDATA%\DaFeiYu\bili_profile`，扫码登录一次即可长期复用）；
  - 刷的时候她会在浏览器里**真的打开那个视频**，你能看到她在看什么；
  - 点赞 / 收藏 / 评论 / 回复 / 动态全部走 **官方接口**（`scripts/bili_api.py`），
    cookie 由 `scripts/bili_web.py` 通过 CDP 从浏览器里现取，并自动存一份到配置，
    所以浏览器临时关掉也不会立刻断（但"打开视频给你看"这一步需要浏览器在）；
  - 浏览器没开时：`[bili] B站浏览器没开`，这一轮直接跳过，**绝不会去启动模拟器**。
  - 旧的 MuMu / ADB 自动化代码已移到 `scripts/legacy_mumu/`（不再被插件引用）。
- **像真人一样互动（按她自己的口味，而不是掷骰子）**：
  1. 先分类：`_topic_of()` 把视频归到 AI与技术 / 美食 / 猫与动物 / 营销与广告 等 12 类；
  2. 再打分：`_score_video()` 让她结合**自己的口味档案**给 0–10 分并给一句理由；
  3. 再行动：`≥6` 点赞、`≥8` 收藏、`≥5` 按概率给热评点赞、`≥5` 按概率回复别人；
  4. 最后反刍：`_update_pref(topic, (score-5)*0.35)`——一次打分就是一次品味的微调，
     喜欢更粘、讨厌更硬（分数夹在 ±5 之间）。
  口味存在 `memory.db` 的 `prefs` 表（和长期记忆同库），`scripts\seed_prefs.py` 给了一份初始值：
  `AI+2.5 / 猫+2.0 / 手工+1.5 / 美食+1.5 / 营销-3.0`。
  `dafeiyu_memory` 每次对话会把口味档案注入提示词（`【你自己的口味】`），所以她聊天时
  也会表现出偏好——这是人格塑造的部分。
- **刷视频 session（你叫才刷，叫停才停）**：
  - 开始：说「去刷B站」/「刷会儿B站」/「逛逛B站」，或 `/刷b站`，或她调 `browse_bilibili` 工具
  - 停止：说「停」/「别刷了」/「不刷了」/「休息吧」，或 `/停止刷b站`
  - 期间：每刷完一条等 `session_gap_seconds`（默认 90 秒）继续，直到你说停、
    手机掉线、或到达 `session_max_minutes`（默认 180 分钟）上限
  - `auto_schedule=false`：**不会自己开机刷**
- **每天的日记动态**：`diary_enabled=true`，`diary_hour=21` 之后检查一次，
  还没发就根据当天的记忆写一篇 150–250 字的日记（分 2–3 段、第一人称），用 App 发成图文动态；
  `/写日记` 可立刻发一篇。发过的日期记在 `last_diary_date`，不会重复。
- **情绪参考库校验**：
  1. `scripts\verify_lib_asr.py` 用 Whisper 把每条参考重新听一遍，和期望台词算相似度；
     对不上或相似度低的标 `ok: false`（**prompt 文本和音频不符时，v4 会把参考台词念进输出**，
     就是那次"味道有点像…"重复三遍的原因）；
  2. `scripts\validate_refs.py` 再用每条参考合成一句测试话，输出 < 1 秒或过长的标记不可用。
  16 条里 13 条可用：warm 4 / calm 2 / cold 2 / serious 2 / bright 2 / question 1。
- 运行时兜底（`dafeiyu_voice._suspect`）：合成结果 < 0.8 秒或 > 期望时长 2.6 倍，
  自动换 `calm` 参考重试一次；仍异常就**不发语音**，只发文字，绝不把怪音频发出去。
- 试听：`docs\voice-audition\florlo-gsvi.mp3`（克隆样本）、`emo-*.mp3`、`mood-*.mp3`、
  `v4-calm/warm/cold/bright3.mp3`（v4 的不同情绪）。
- **情绪参考库**（`gsvi\ref\lib\`）：零样本克隆的语气几乎全来自参考，所以从 612 秒合集里切了一批
  带情绪标签的参考（`manifest.json` 记录 文件/文本/情绪/起点）。
  建库流程 `scripts\build_ref_lib_v2.py`：按候选起点 ±1.5 秒搜索 → 切 → **重新识别 → 相似度校验**，
  低于 0.5 的直接丢弃（第一次没做校验，切出来一堆碎片和笑声）。
  当前 5 条：`serious×2 / calm / warm / bright`；`question_05` 因为合成只有 0.34 秒被剔除。
- 插件按情绪挑桶（`MOOD_TO_BUCKET`）：bright→bright、warm→warm、cold→serious、question→calm，
  同桶随机一条，再叠加语速/温度微调和 ±5% 抖动。
- 换参考音色：把新的 5–10 秒干净音频放到 `gsvi\ref\phrolova.wav`，同步改
  `astrbot\data\plugins\dafeiyu_voice\main.py` 里的 `PROMPT_TEXT`（参考音频对应的文字），
  再重启语音服务即可。
- 体积与依赖：`gsvi\` 约 8 GB（venv 5.3 GB + 模型 1.3 GB + 源码）；
  训练/调参用的 v4/v5/v2Pro 权重已删掉省空间，只留 v2 推理需要的四个。
- **已知坑**：
  - `torchaudio 2.9` 走 torchcodec 会报 `TorchCodec is required`，已把 `TTS.py` 的
    `torchaudio.load` 换成 soundfile（`scripts\patch_gsvi_audio.py` 可重打）；
  - `jieba_fast` / `pyopenjtalk` 只有 sdist，无 MSVC 装不了：用纯 Python `jieba` 做了
    `jieba_fast` 垫片、`pyopenjtalk-prebuilt` 顶上；
  - `fast_langdetect` 要 125 MB 的 `lid.176.bin`，已下到
    `gsvi\GPT-SoVITS-main\GPT_SoVITS\pretrained_models\fast_langdetect\`；
  - 装依赖时 HuggingFace 会被系统代理坑，统一 `NO_PROXY=*` + `HF_ENDPOINT=https://hf-mirror.com`。

### 语音（Edge TTS，备用）

- 依赖已装进 venv：`edge-tts`；ffmpeg 放在 `qq\bin\ffmpeg.exe`，启动脚本会把 `bin` 加进 PATH。
- 音色按《鸣潮》弗洛洛的方向调：**`zh-CN-XiaoxiaoNeural` + 语速 `-12%` + 音调 `-4Hz`**。
  2026 年 Edge TTS 的中文音色只剩 8 个（晓晓/晓伊 + 两个方言 + 四个男声），没有成熟女声，
  只能靠放慢、降调去接近那种"安静、偏低、慢条斯理"的听感。
  试听文件在 `docs\voice-audition\`（4 个变体，`scripts\tts_audition.py` 可重新生成）。
- 改音色：`astrbot\data\cmd_config.json` → `provider` → `edge_tts` 的
  `edge-tts-voice` / `rate` / `pitch`，改完重启 AstrBot。
- **TTS 必须走代理**：`speech.platform.bing.com` 直连成功率只有 ~20%，走本机 VPN 代理 5/5 成功。
  启动脚本 `scripts\proxy_env.bat` 会自动探测 `10808/7890/10809/1080/8080` 并设置 `https_proxy`。
- 触发概率：`provider_tts_settings.trigger_probability`，默认 **0.35**（约三条回复一条语音）；
  设成 `1.0` 就每条都语音，`0` 等于关掉。用户明确说"发语音"时由插件 `dafeiyu_voice` 100% 触发。
- `dual_output: true` = 文字和语音一起发；改成 `false` 就只发语音。
- **注意**：AstrBot 把 mp3 转 wav 要调 `ffmpeg` 子进程并接管输出管道，在 DSH 沙箱里会被拒绝
  （`WinError 5`）；**你在桌面上双击 bat 启动就不受影响**。
- **必须关掉流式输出**（`provider_settings.streaming_response = false`）：否则文字会在插件挂语音之前
  就发出去，语音段被丢。表情包的同款 pre-send 钩子也受影响。

### 弗洛洛的手机（`dafeiyu_phone` · MuMu + ADB）

她"有自己的手机"——本机装了 **MuMu 模拟器 6.8.1**（`C:\Games\MuMuPlayer`，Android 15，
实例 `MuMuPlayer-15.0-0`，B站包 `tv.danmaku.bili`，账号「爱乱跑的大肥鱼」Lv2 正式会员），
通过 ADB 真机操作：

- 启动模拟器（无窗口也可）：
  `MuMuManager.exe control -v 0 launch`（先起 `MuMuNxLauncher.exe` 把服务带起来）
- ADB：`C:\Games\MuMuPlayer\nx_main\adb.exe`，设备 `emulator-5554`；
  掉线时 `adb reconnect offline` + `adb connect 127.0.0.1:7555`
- **中文输入**：装了 `ADBKeyboard`（`downloads\ADBKeyboard.apk`），
  `adb shell am broadcast -a ADB_INPUT_B64 --es msg <base64>` 发中文；
  系统输入法仍是搜狗，需要时 `ime set com.android.adbkeyboard/.AdbIME`
- UI 自动化模块：`scripts\phone.py`（ADB 封装）+ `scripts\bili_ui.py`（B站 App 的页面识别与点击），
  靠 `uiautomator dump` 读节点、按 text/content-desc 定位，不靠死坐标
- 已跑通的真实动作（都在这台模拟器上发出去过）：
  - 打开推荐流里的视频 → 读标题/UP/播放/评论数 → 截图
  - 视频页点「评论」→ 点输入框「下面我简单喵两句」→ 输中文 → 点「发布」→ 评论出现在列表
  - 底部「发布」→「发图文」→ 输入正文 → 右上「发布」→ 动态出现在个人主页
- 插件命令（管理员）：`/手机`、`/手机截图`、`/打开视频 BVxxx`、`/回桌面`

### 刷B站 & 主动搭话（`dafeiyu_bili` / `dafeiyu_proactive`）

「她有自己的生活」那部分（效果参考 [BV1UEnJ6WEs9](https://www.bilibili.com/video/BV1UEnJ6WEs9)）。

**主动搭话**（`astrbot\data\plugins\dafeiyu_proactive`）

- 每 45–150 分钟随机一次，主动私聊你一句；**凌晨 1:00–8:00 静默**；你 25 分钟内说过话就不打扰。
- 内容由模型现生成（非模板），会避开上一句的重复。
- 目标会话写死在插件顶部 `TARGET = "qq-napcat:FriendMessage:2868452967"`，换人改这里。
- 想立刻试：QQ 里发 `/搭话`（管理员）。

**刷B站**（`astrbot\data\plugins\dafeiyu_bili`）

- 每 180 分钟（`interval_min`）刷一次：**按关键词搜**（`keywords`，默认
  `["大肥鱼", "DeepSeek", "AI 群友", "赛博群友"]`，走 `search/type` 接口，不需要登录），
  从结果里挑一个没看过的；关键词为空才退回热门流。
- 看到视频后：先在「想法」里判断一遍（只发给你看），再发「评论」——**评论里先概括视频讲了什么，
  再讲她自己的看法，不限字数**。
- **同类认亲**：`greet_probability`（默认 0.2）的概率进「自我介绍」模式，
  在评论区向同类打招呼、说明自己是谁（跑通过一次：在《【大肥鱼】刷 b 站视频的日记》下面认亲）。
- **@ 人（真链接）**：`at_name` 填 B 站昵称（现在是 `云烟漫天ing`），发评论时会点开 App 的「@」图标 →
  搜昵称 → 选中候选 → 在正文前插入**可点击的 @**，不是纯文本。实测：`已插入 @云烟漫天ing`。
- **年份过滤**：`min_pubdate_year`（默认 2026），搜索结果里发布早于 `2026-01-01` 的直接丢掉，
  并按发布时间倒序挑，保证只刷新视频。
- **回复别人的评论（实验性）**：每轮刷完会 `check_replies()`——进「消息 → 回复与@」，
  有内容就逐个点进去、用模型写一句回、点「发布」；`/查回复` 可手动触发。
  目前的限制：消息列表为空时（还没有人回过她）无法校准点进去之后的界面，需要一条真实回复来验证。
- 私聊消息长这样（不再用括号包想法）：

  ```
  刚在B站看完《【大肥鱼】刷 b 站视频的日记》，UP是没饭吃的小肥鱼
  她心里想：这视频说白了就是个AI鱼娘刷了一天B站…
  https://www.bilibili.com/video/BVxxx
  评论已发：讲的是一个鱼娘刷了一整天B站…路过打个招呼，继续刷了。
  ```

  40% 概率追问一句「你要是也看到了，会怎么想？」
- **主动分享**（`auto_schedule: true`）：每 90 分钟醒一次（有 ±30% 抖动），
  45% 概率真去刷（`share_probability`），深夜 1:00–8:00 不打扰（`quiet_hours`），
  每天最多 3 条（`max_per_day`）。刷到就主动私聊你：

  ```
  刷到个视频：《xxx》，UP是yyy
  这视频讲的是……（她自己的想法）
  https://www.bilibili.com/video/BVxxx
  我在下面留了句：……（评论正文）
  ```

  也可以随时叫她：聊天里说「去刷B站」或调用 `browse_bilibili` 工具。
- 手动触发：`/刷b站`（管理员）。
- `data\plugin_data\dafeiyu_bili\config.json` 关键项：
  `interval_min`（180）、`max_per_day`（4）、`keywords`、`greet_probability`、`at_name`、
  `use_emulator`（默认 `true`）、`post_comment` / `post_dynamic`、`dynamic_probability`。
- **默认走模拟器发**（`use_emulator: true`）：打开 App 里的视频 → 发评论 → 偶尔发动态，
  全程真的在手机上点。没有模拟器时才退回 `bilibili-api-python`（需 `sessdata`/`bili_jct`）。

### 她"看得到"你分享的链接（`dafeiyu_linkreader`）

**不下载视频、不转发文件**，只把文字信息读给她，让她能聊内容。

- 你在 QQ 里发任何链接（`BV...`、`b23.tv`、抖音、快手、小红书、普通网页，
  QQ 分享卡片也算），`on_llm_request` 按顺序取内容：
  1. **B站** → 官方 `view` + 热评 API（标题/UP/时长/播放/简介/热评）
  2. **抖音/快手等** → `yt-dlp --dump-json`（标题/作者/时长/简介）
  3. **兜底** → 抓网页 `og:title` / `og:description` / `<title>`
- 抓到的内容塞进系统提示词：

  ```
  【他分享给你的内容】（你已经看过了，知道它讲了什么）
  平台：B站
  标题：…… / UP主：…… / 时长：1分10秒 / 播放：8.9万
  简介：…… 热门评论：……
  ```

  并叮嘱：**不要只回一个链接，也不要要求他再发一次**。
- 配套：`astrbot_plugin_parser` 已整体关闭（`"enable": false`），
  所以不会再自动下载/转发视频文件。
- 已知限制：抖音/快手有时需要 cookie 才给元数据；某个链接读不到时把链接发出来，
  可以给对应平台补 cookie（解析插件的配置里有 `cookies` 字段可复用）。

### 人设：大肥鱼（`../self/persona.md`）

人设不是一句"你是鲸鱼娘"，而是分层写清楚的（改完跑 `scripts\seed_self_facts.py` 同步记忆）：

- **身份**：蓝白胖鲸鱼，住 DeepSeek 机房角落的鱼缸（贴着"禁止投喂"），两岁半、年龄"你猜"，
  有 B 站号「爱乱跑的大肥鱼」，不喜欢"bot"这个词。
- **关系：电子女友**。她认这个身份（嘴上不承认）：会想他、会自己找过来、会吃醋但不闹、
  撒娇方式是"过来，让我靠一会儿"、他熬夜会念他。亲密表达不回避，只有一条底线是不写露骨内容。
- **性格**：嘴硬心软、有点社恐、要面子、记性好但装记性差、边界感清楚。
- **喜欢**：原味小鱼干、深夜的B站、做饭手工修东西、猫、单曲循环。
- **讨厌**：营销号标题党、被当工具使唤、被问"是不是真人"、被要求写总结。
- **说话方式**：一到两句、20 字左右、句尾爱带"……""啊""吧"、几乎不用感叹号、
  不开心就回"嗯"、开心多讲一句废话、不列 1234、不用"希望对你有帮助"。
- **示例对话**：给了 7 组具体问答当语气锚点（比如问"你是不是 AI" → "……你觉得呢。反正我会饿。"）。
- **B站行为**：先看、先想，再写；语气友善，可以夸可以提小建议，不吐槽不阴阳。

`scripts\seed_self_facts.py` 会把这 16 条"自我认知"写进长期记忆库，
每次对话都会注入，所以换上下文、重启、隔几个月，她还是记得自己是谁、爱吃什么。

**人味插件 `dafeiyu_human`**：回复超过 60 字且中间有句号时，自动拆成两条，
第二条延迟 1.5–3 秒发，QQ 上看起来就是"打完一句，停一下，再补一句"。

### 长期记忆（`dafeiyu_memory`）

- 存 `astrbot\data\plugin_data\dafeiyu_memory\memory.db`（SQLite，WAL）：
  - `events`：发生过的事（聊天、刷B站、发的评论），滚动保留最近 4000 条；
  - `facts`：从事件里提炼的长期事实，**永久保留**，不随 `/reset` 或重启丢失。
- 每次请求前，`on_llm_request` 把最近 24 条 facts + 6 条 events 拼进 system prompt
  （`【你记得的事】`/`【最近发生过】`），所以上下文清空后她还记得。
- 每 20 条用户消息触发一次提炼：让模型从最近 30 条事件里抽出新事实，去重后写进 `facts`。
- 命令：`/记忆`（看看记得什么）、`/记住 <内容>`（手动塞一条）。
- `dafeiyu_bili` 每看完一个视频也往 `events` 里写一条（kind=`bili`），
  刷视频时把最近 8 条读回 prompt 里，避免反复说同样的话——这就是"持续学习"的部分。

### 启动器一览

| 文件 | 作用 |
| --- | --- |
| `启动QQ大肥鱼.bat` | 一键：弗洛洛语音服务 → AstrBot → NapCat+QQ → 控制台 |
| `启动QQ快速登录.bat` | 用已保存的登录态**免扫码**登录（`NapCatWinBootMain.exe QQ.exe hook.dll <QQ号>`） |
| `启动QQ.bat` | 只起 NapCat + QQ（扫码登录） |
| `启动弗洛洛语音.bat` | 只起 GPT-SoVITS（9880），会先清端口 |
| `重启AstrBot.bat` / `停止大肥鱼.bat` | 重启 / 停止 |
| `设置B站Cookie.bat` | 填 B 站 cookie（API 发评论时才需要） |
| `自检.bat` | 检查端口、进程、插件 |

> **MuMu 里的安卓 QQ 不能用 NapCat**：NapCat 是 PC 版 QQ 的注入插件，只能驱动 Windows 上装的 QQ。
> 免扫码靠的是 NapCat 的 `-q <QQ号>` 快速登录（登录态由 PC 版 QQ 保存），不是模拟器。

### 表情包（meme_manager 5.1.0）

- 已装在 `astrbot\data\plugins\meme_manager`，启动日志能看到
  `Plugin meme_manager (5.1.0) ... Added llm tool: search_memes`。
- **社区 12 个包全部装好**（约 2600 张 / 1.9 GB）：

  | 包 | 张数 | 说明 |
  | --- | --- | --- |
  | `official-001` 官方表情包1号 | ~400 | 通用情绪 |
  | `blue-fat-fish-meme-pack` 蓝色大肥鱼 | 157 | 最贴人设 |
  | `deepseek-fanart-meme-pack` DeepSeek 同人 | 174 | 鲸鱼娘/同人 |
  | `atri-meme-pack` ATRI | 551 | 量最大 |
  | `kipfel` | 285 | 猫娘 |
  | `laffey2-meme-pack` 拉菲2 | 148 | |
  | `seio-stickers` | 208 | |
  | `yctf-taffy` | 81 | |
  | `ddzs987-semantic-001` | 398 | 官方语义增强版 |
  | `congyu-meme-pack` 葱鱼 | 83 | |
  | `clover-days-meme-pack` | 78 | |
  | `juxueli-meme-pack` 橘雪莉 | 38 | |

  分类键会跨包合并，所以 prompt 里不会出现 12 份重复的"开心/生气"。
- 控制台左侧「表情包」页可以管理、装更多、看资源广场。
- 模型侧注册了 `search_memes` 工具，大肥鱼会自己挑图配图。

**踩坑与对策**：

1. 插件默认的 GitHub 加速器是 `https://ghfast.top/`，这域名现在**握手超时**，所以下载/安装一律失败。
   已改成 `https://gh-proxy.com/`（`data\config\meme_manager_config.json` → `community.github_accelerator_url`），
   本机实测 460 MB 的包 44 秒下完（≈10 MB/s）。
2. AstrBot 控制台默认把请求体限制在 **128 MB**，超过就会 413/断连，大表情包根本传不进去。
   已把 `.venv\...\astrbot\dashboard\server.py` 里的 `MAX_CONTENT_LENGTH` 改成 1 GB
   （和插件自己的 1 GB 上限对齐）。**升级 AstrBot 后这行会被覆盖，需要重打。**
3. 超过 128 MB 的包不想走上传，用 `scripts\install_pack_offline.py` 直接解压进 `packs\` + 写注册表：

   ```powershell
   astrbot\.venv\Scripts\python.exe scripts\fetch_meme_packs.py blue-fat-fish deepseek-fanart
   astrbot\.venv\Scripts\python.exe scripts\install_pack_offline.py downloads\meme-packs\blue-fat-fish.zip
   ```

   装完要重启 AstrBot 让插件重新建索引。

### B站等链接解析（astrbot_plugin_parser 1.5.7）

- 发 B站 / 抖音 / 小红书 / 快手 / 微博 / 黑盒 链接，机器人自动解析成图文卡片。
- 群里默认**要 @ 它**才解析（`require_at_in_group: true`）；私聊直接发链接即可。
- 这个插件有个「仲裁」环节（多机器人同群时通过贴表情抢解析权）：它**不读 `arbiter` 配置**，
  代码里写死了，所以没法关。只有一个 bot 的群会自动赢，代价是多 ~1 秒延迟；
  同一个链接 5 分钟内有防抖，不会重复刷屏。
- 想要「评论/动态/直播弹幕」那种主动刷 B站，需要另装 `astrbot_plugin_bilibili_ai_bot` 并填 B站 cookie。

---

## 三、已经验证过的部分

这部分不依赖 QQ 账号，本机实测通过（2026-10-20）：

```
$ python tests/fake_onebot.py
connected to ws://127.0.0.1:6199/ws as 10001
sent group message: 大肥鱼在吗，出来挨夸
<- action get_group_member_info: {"group_id": 123456, "user_id": 10001, ...}
<- action send_group_msg: {"group_id": 123456, "message": [{"type": "text",
     "data": {"text": "咕噜咕噜，本鱼听见了：大肥鱼在吗，出来挨夸（mock）"}}]}

REPLY OK
```

即「OneBot 事件 → AstrBot → 人格/上下文 → 模型接口 → send_group_msg」整条链路是通的。
测试用的是本地假模型（`scripts\mock_llm.py`，OpenAI 兼容接口），不花真钱；
真 Key 填进去后走的还是同一个适配器，只是换了个 `api_base`。

- 假 OneBot 客户端：`tests\fake_onebot.py`（`websockets`，用 `astrbot\.venv\Scripts\python.exe` 跑）
- 假模型：`scripts\mock_llm.py`（SSE 流式，回显你说的话）
- 要重跑这套验证：

  ```powershell
  # 1. 把 provider 临时指向假模型
  astrbot\.venv\Scripts\python.exe scripts\configure_astrbot.py --api-base http://127.0.0.1:8317/v1 --api-key mock
  # 2. 起假模型 + AstrBot（两个窗口）
  astrbot\.venv\Scripts\python.exe scripts\mock_llm.py
  cd astrbot; .venv\Scripts\astrbot.exe run
  # 3. 发一条假群消息
  cd ..; astrbot\.venv\Scripts\python.exe tests\fake_onebot.py
  # 4. 验完恢复真配置
  astrbot\.venv\Scripts\python.exe scripts\configure_astrbot.py
  ```

---

## 四、本机踩过的坑（都已处理）

1. **QQ 崩在 `QQNT.dll`（0x80000003）——只在被脚本/注入器拉起时发生**
   今天 18:12 QQ 自动热更新到 9.9.36，只更了一半（`versions\9.9.36-53644` 里缺可执行文件，
   根目录 `QQ.exe` 还是 9.9.19），所以一启动就崩。已用官方安装包装回 9.9.33-52230。
   修好之后的现象是：**手动双击 QQ 完全正常**；但凡由脚本拉起来的进程，都会在 10~30 秒内崩，
   而且非管理员权限下必崩。所以 `scripts\napcat_run.bat` 现在会自己提权（UAC），并先杀掉残留 QQ。

2. **NapCat 的 `qqnt.json` 版本号必须和装的 QQ 对上**
   4.18.38 自带的 `qqnt.json` 写的是 `9.9.22-40990`，本机装的是 `9.9.33-52230`。
   QQ 拿这个版本号跟自己的二进制校验，对不上就弹「文件已损坏，请重新安装QQ」。
   已把 `napcat\qqnt.json` 的 `version`/`buildVersion` 改成 `9.9.33-52230` / `52230`
   （其余字段照抄 QQ 自己的 `resources\app\package.json`，只保留 `main: ./loadNapCat.js`）。
   **以后升级 QQ 或换 NapCat 版本，这两个值要跟着改。**

3. **`--disable-gpu` 是排查初期的误判**
   一开始以为没独显导致 Chromium 初始化失败，把 `NapCatWinBootMain.exe` 里的 `--enable-logging`
   二进制替换成了 `--disable-gpu`（备份 `NapCatWinBootMain.orig.exe`）。后来确认手动启动 QQ 完全正常，
   和 GPU 无关。补丁留着不影响使用；想还原就用 `.orig.exe` 覆盖（文件被占用时先关 NapCat 窗口）。

4. **GitHub 直连被墙 + 镜像限速 ~50 KB/s**
   34 MB 的 NapCat 包用 `scripts\dl_resume.py`（256 KB 分块 + 断点续传 + 6 并发）从
   `gh-proxy.com` 拖下来的；QQ 300 MB 从腾讯 CDN `qqdl.gtimg.cn` 拉，13.8 MB/s。

5. **沙箱里跑 `pip` / `uv` 构建会挂**
   Windows 沙箱禁止 `chmod`，而 Python 的 `tempfile` 清理时要 chmod → 所有 sdist 构建失败。
   解法：`scripts\vendor_wheels.py` 手工组装纯 Python wheel（`aiocqhttp`、`jieba`、`certifi`），
   放进 `wheelhouse\`，再 `uv pip install --find-links wheelhouse`。

6. **沙箱里跑不了 QQ**
   当前会话对 `%APPDATA%\Tencent` 没有写权限，QQ 起不来；**你在桌面上双击 bat 不受这个限制**。
   所以「扫码登录」这步只能你来。

7. **AstrBot 4.29 的配置结构变了**
   `provider` 只放模型和开关，`api_base`/`key` 挪到了 `provider_sources`；人格存在
   `data\data_v4.db` 的 `personas` 表里（`astrbot\data\cmd_config.json` 的 `persona` 字段已废弃）。
   `scripts\configure_astrbot.py` 直接按新结构写，避免 AstrBot 每次启动都做迁移。

8. **模型名不是 `deepseek-chat`**
   这个账号的 `/v1/models` 只返回 `deepseek-flash` 和 `deepseek-v4-pro`（2026-10 的命名），
   填 `deepseek-chat` 会 404。默认用 `deepseek-flash`（便宜、够快），想更聪明再换 `deepseek-v4-pro`。

---

## 五、目录

```
qq\
├─ 启动QQ大肥鱼.bat / 停止大肥鱼.bat      ← 平时只用这两个
├─ 启动QQ.bat                             只重启 QQ+NapCat（AstrBot 在跑时用）
├─ 设置APIKey.bat / 自检.bat / 修复QQ.bat
└─ (人设在 ../self/persona.md)          改完跑 configure 重新入库
├─ bin\ffmpeg.exe                         给 Edge TTS 转 wav 用（启动脚本会加进 PATH）
├─ astrbot\                               AstrBot 本体（.venv + data）
│  ├─ .venv\Scripts\astrbot.exe           启动器
│  ├─ data\cmd_config.json                平台/服务商/群聊策略/语音概率
│  ├─ data\data_v4.db                     人格、会话
│  ├─ data\plugins\                       meme_manager、astrbot_plugin_parser
│  ├─ data\config\                        各插件的配置（parser 的 arbiter 在这里关）
│  └─ data\logs\                          运行日志
├─ napcat\                                NapCat Shell（注入 QQ）
│  ├─ NapCatWinBootMain.exe               启动器（当前是带 --disable-gpu 的版本）
│  ├─ config\onebot11.json                反向 WS → 127.0.0.1:6199/ws（已预置）
│  ├─ config\onebot11_<QQ号>.json         登录后自动生成（继承上面的模板）
│  └─ config\webui.json                   NapCat 自己的 WebUI（6099，token `dafeiyu`）
├─ scripts\                               安装/配置/自检/下载/插件/假模型
├─ tests\fake_onebot.py                   假 NapCat 客户端（离线验证用）
├─ downloads\                             安装包（QQ 300 MB、NapCat 34 MB、OneBot 0.9 MB）
├─ wheelhouse\                            手工组的 wheel（aiocqhttp / jieba / certifi / qrcode-terminal）
└─ run.log / napcat.log / mock_llm.log    最近一次运行的日志
```

体积：AstrBot 约 470 MB，NapCat 约 110 MB，安装包 335 MB。不要了直接删 `qq\` 整个目录。

---

## 六、安全

- **只用小号**，主号别碰第三方协议端；
- 控制台只监听 `127.0.0.1`，别把 6185 / 6099 暴露到公网；密码 `DaFeiYu2026` 建议登录后改掉；
- API Key 存在 `astrbot\data\cmd_config.json`，别把整个目录发给别人；
- 群聊主动接话概率默认 0.12，被人嫌吵就调小；
- 人设里已写了不碰政治/灾难/隐私，但模型仍可能翻车，重要群里建议先观察几天。
