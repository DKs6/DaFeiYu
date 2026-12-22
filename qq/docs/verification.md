# 部署验证记录（2026-10-20 晚）

环境：Windows 11 build 26200，Python 3.12.15（uv 管理），无独显 / 远程会话。
本机 `%APPDATA%\Tencent` 在 DSH 沙箱里不可写，所以 **QQ 登录这一步没法在会话内完成**，
能离线验证的都验了，结果如下。

---

## 1. 组件与版本

| 组件 | 版本 | 校验方式 |
| --- | --- | --- |
| AstrBot | 4.29.1 | `astrbot --version` → `4.29.1` |
| Python venv | 3.12.15 | `.venv\Scripts\python.exe -V` |
| NapCat Shell | 4.18.38 | `NapCat.Shell.zip` 34.2 MB，zip 完整性通过（811 个条目） |
| 本机 QQ | 9.9.33-52230 | `versions\config.json` 的 `curVersion` |

## 2. 控制台

```
GET  http://127.0.0.1:6185              -> 200
POST /api/auth/login {astrbot, DaFeiYu2026} -> 200 (返回 token)
```

`astrbot\run.log`：

```
[Core] [INFO] [core.persona_mgr:64]: Loaded 2 personas.
[Core] [INFO] [platform.manager:144]: Loading IM platform adapter aiocqhttp(qq-napcat) ...
[Core] [INFO] [dashboard.server:707]: AstrBot v4.29.1 WebUI is ready  http://127.0.0.1:6185
```

## 3. OneBot 链路（不需要 QQ）

`tests\fake_onebot.py` 冒充 NapCat，用 `X-Client-Role: universal` + `X-Self-ID` 连上
`ws://127.0.0.1:6199/ws`，发一条群消息（带 @），AstrBot 处理完通过同一个 WS 调 `send_group_msg`：

```
$ python tests/fake_onebot.py --text "你是大肥鱼吗"
connected to ws://127.0.0.1:6199/ws as 10001
sent group message: 你是大肥鱼吗
<- action get_group_member_info: {"group_id": 123456, "user_id": 10001, ...}
<- action send_group_msg: {"group_id": 123456,
     "message": [{"type": "text", "data": {"text": "咕噜咕噜，本鱼听见了：你是大肥鱼吗…（mock）"}}]}

REPLY OK
```

`data\logs\fake_onebot.jsonl` 里保留了每次调用的原始 JSON（含 `echo` 序号）。

## 4. 人格确实进了 system prompt

把 provider 临时指向 `scripts\mock_llm.py`（OpenAI 兼容假模型），它把收到的 system prompt
落盘，内容见 `docs\system-prompt-sample.txt`：

```
You are running in Safe Mode.
...
# Persona Instructions

你是「大肥鱼」，DeepSeek 家的鲸鱼娘，QQ 群里都叫你大肥鱼。…
# 在群里
- 你是群友之一：不抢话、不刷屏，没被叫到的时候可以安静。
…
```

即：安全模式护栏 + `# Persona Instructions` + `persona-dafeiyu.txt` 全文。

## 5. 真模型实测（2026-10-20 22:05）

填了真 Key、模型改成 `deepseek-flash` 之后，用同一个假 NapCat 客户端发真消息，真模型回答：

```
$ python tests/fake_onebot.py --text "大肥鱼，用一句话夸夸我"
<- action send_group_msg: {"group_id": 123456, "message": [{"type": "text",
     "data": {"text": "你这人吧，一开口就让人想多聊两句（夸完了，该喂鱼干了吧）"}}]}

REPLY OK
```

顺带发现：这个账号的 `/v1/models` 只有 `deepseek-flash`、`deepseek-v4-pro` 两个模型，
`deepseek-chat` 会 404，所以默认模型用 `deepseek-flash`。

## 6. 没验到的部分

| 项目 | 原因 | 谁来验 |
| --- | --- | --- |
| QQ 扫码登录 | 沙箱对 `%APPDATA%\Tencent` 只读，QQ 起不来 | 你双击 `启动QQ大肥鱼.bat` |
| QQ 当前可用性 | 今天 18:12 QQ 热更新到 9.9.36 只更了一半，启动崩在 `QQNT.dll`（`0x80000003`）；现已装 9.9.33，但仍提示「文件已损坏」，需管理员重装 | 双击 `修复QQ.bat` |
| NapCat 注入 | 已确认 hook DLL 被注入 QQ（`NapCatWinBootHook.dll` 出现在 QQ 进程模块里），但 QQ 自身起不来，链路停在登录前 | 同上 |

## 7. 复现命令

```powershell
cd DaFeiYu\qq
python scripts\selfcheck.py                       # 现状体检
astrbot\.venv\Scripts\python.exe scripts\configure_astrbot.py --api-base http://127.0.0.1:8317/v1 --api-key mock
astrbot\.venv\Scripts\python.exe scripts\mock_llm.py      # 窗口 A
cd astrbot; .venv\Scripts\astrbot.exe run                 # 窗口 B
cd ..; astrbot\.venv\Scripts\python.exe tests\fake_onebot.py   # 窗口 C
astrbot\.venv\Scripts\python.exe scripts\configure_astrbot.py  # 验完恢复真配置
```
