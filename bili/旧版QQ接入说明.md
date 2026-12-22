# QQ 大肥鱼：AstrBot 方案（结合 BV1pMJv6WEmr）

参考视频：[10分钟教会你如何用AstrBot+NapCat本地部署一个属于自己的QQ大肥鱼](https://www.bilibili.com/video/BV1pMJv6WEmr)
（UP：冬尼cold）。视频里的组合是 **AstrBot + NapCat + `astrbot_plugin_group_chat_plus`**。

这个目录是把那套做法接到本机的一份记录 + 现成配置。**和自研版二选一**，不要同时抢同一个 QQ。

---

## 两种方案怎么选

| | 自研版（`dafeiyu/`） | AstrBot 版（`astrbot/`） |
| --- | --- | --- |
| QQ 接入 | 自己的 OneBot 客户端 | AstrBot 的 aiocqhttp 适配器 |
| 人格/记忆 | 我们写的 persona + SQLite | AstrBot WebUI 里配人格 + 自带会话 |
| 插件生态 | 无 | 插件市场（群聊增强、表情包、联网…） |
| 控制台 | 我们的小网页 | AstrBot WebUI（更好看、功能多） |
| B 站/桌宠 | 有 | 无 |

想快速得到一个"像视频里那样"的 QQ 大肥鱼 → 用 AstrBot。
想要 B 站刷视频评论、桌面宠物、离线 mock → 用自研版。

---

## 本机配置（已就绪的部分）

- Python 3.10：`C:\python\python3.10.4\python.exe`（AstrBot 要求 3.10~3.12）
- 虚拟环境：`DaFeiYu\astrbot\.venv`
- Lagrange 协议端：`DaFeiYu\tools\lagrange`（NapCat 在本机跑不起来，见下）
- 人格文本：`astrbot\persona-大肥鱼.txt`（直接粘进 AstrBot 的人格设置）

### 为什么用 Lagrange 而不是 NapCat

视频里 NapCat 用的是"无头 QQ"（自带 QQ 9.9.33）。这台机器是 Windows 11 build 26200，
那个 QQ 一启动就在 `QQNT.dll` 里崩（异常码 `0x80000003`），换官方安装包重铺 payload 也一样。
Lagrange 不依赖本机 QQ，扫码即登，对外还是 OneBot v11，AstrBot 照样能接。

视频置顶评论里的两个坑也一并记在这：

- **NapCat 安装器「错误码 2」**：删掉带 Shell 的文件夹和压缩包，把 `NapCat.Shell.zip`
  手动放进去（不用解压），再运行安装器；
- **AstrBot 安装时提示 no Python 3.10 asset**：镜像站没有 3.10，去
  `mirrors.huaweicloud.com/python/` 下 3.10 装上（勾 Add Python to PATH），再 `pip install astrbot`。

---

## 启动顺序

1. **协议端（Lagrange）**：双击 `启动QQ机器人.bat`
   - 窗口里出现二维码 → 小号扫码 → 显示 online
   - 它同时提供 OneBot HTTP（3000）和反向 WS（给 AstrBot 用）

2. **AstrBot**：双击 `启动AstrBot.bat`
   - 第一次启动会生成 `astrbot\data\cmd_config.json`，并在控制台打印 WebUI 地址
     （一般是 <http://127.0.0.1:6185>，初始账号 `astrbot` / `astrbot`）

3. **WebUI 里点三下**：
   - **服务提供商** → 新增 DeepSeek（填 API Key、模型 `deepseek-chat`）
   - **人格** → 新建「大肥鱼」，把 `persona-大肥鱼.txt` 全文粘进去，设为默认
   - **消息平台** → 启用 `aiocqhttp`，反向 WS 端口保持 `6199`，然后在 Lagrange 的
     `appsettings.json` 里加一条反向 WS（见下）

4. **在群里 @ 它**，或者在 WebUI 的调试页发一句话测试。

### Lagrange 侧的反向 WS 配置

编辑 `tools\lagrange\Lagrange.OneBot\bin\Release\net9.0\win-x64\publish\appsettings.json`，
在 `Implementations` 里加一条（端口要和 AstrBot 的 aiocqhttp 一致）：

```json
{ "Type": "ReverseWebSocket", "Host": "127.0.0.1", "Port": 6199, "Suffix": "/ws", "ReconnectInterval": 5000 }
```

---

## 群聊增强插件

视频里用的是 `astrbot_plugin_group_chat_plus`。在 AstrBot WebUI 的「插件市场」里搜
`group_chat_plus` 安装，或在插件页填仓库地址：

```
https://github.com/AstrBotDevs/astrbot_plugin_group_chat_plus
```

它负责"群里像人一样接话"：白名单、概率回复、上下文、@ 触发等。装好后记得在插件配置里
把触发概率调到 0.1~0.3，别让它刷屏。

---

## 风险

- 第三方协议端（Lagrange / NapCat）都算非官方客户端，**一定用小号**；
- 群里刷屏、发广告、引战都容易触发风控；
- AstrBot 默认监听 `0.0.0.0:6185`，本机用没问题，别直接暴露到公网（要改密码）。

---

## 实测踩坑（2026-10-20 本机）

1. **pip install astrbot 卡住**
   - 表现：停在 Collecting ... 或 Resolving 十几分钟不动、CPU 空转，或者某个大 wheel 下载没进度条。
   - 原因：pip 旧版解析器回溯 + 单个大包下载卡住，不是死机。
   - 解法（本机 100 秒装完）：
     `at
     astrbot\.venv\Scripts\uv.exe pip install astrbot --python astrbot\.venv\Scripts\python.exe ^
        --index-url https://mirrors.aliyun.com/pypi/simple --allow-insecure-host mirrors.aliyun.com
     `
     需要先 pip install uv；uv 的缓存目录如果报「拒绝访问」，把 UV_CACHE_DIR 指到项目里
     （set UV_CACHE_DIR=%~dp0.tmp\uv-cache）。安装AstrBot.bat 已经内置这套回退。

2. **Lagrange 崩在 PingException ... 拒绝访问**
   - 它连服务器前要用 ICMP 选「最优服务器」，非管理员时 .NET 的 ping 被拒，异常没被捕获直接退。
   - 另外默认的 EventLog 日志 provider 写系统事件日志也会因为没权限崩（已用
     "Logging": {"EventLog": {"LogLevel": {"Default": "None"}}} 关掉）。
   - 解法：**以管理员身份运行**。启动QQ机器人.bat 现在会自己申请 UAC。

3. **AstrBot 首次启动要初始化**
   - strbot init 会问「当前目录是不是根目录」，创建 .astrbot 标记文件后就不再问；
   - 启动AstrBot.bat 会自动补这个文件，然后 strbot run；
   - WebUI：<http://127.0.0.1:6185>，初始账号 strbot / strbot。