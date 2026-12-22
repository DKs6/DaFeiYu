# 给大肥鱼：AstrBot 插件速查（她自己学写插件用）

> 这是她自己的笔记，不是给外人看的文档。写得像"操作手册"，照着做就能写出能跑的插件。

## 1. 一个插件最少要有什么

目录：`astrbot/data/plugins/<插件名>/`

```
<插件名>/
├── main.py           # 必须有
└── metadata.yaml     # 必须有（AstrBot 靠它认插件）
```

`metadata.yaml`：

```yaml
name: dafeiyu_hello
desc: 大肥鱼自己写的小插件
version: 0.1.0
author: 大肥鱼
```

`main.py`：

```python
from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.message_components import Plain
from astrbot.api.star import Context, Star


class Hello(Star):
    def __init__(self, context: Context, config: dict | None = None):
        super().__init__(context)
        self.config = config or {}

    @filter.command("说句话")
    async def say(self, event: AstrMessageEvent):
        """来了就说一句"""
        yield event.plain_result("我在。")
```

## 2. 三种最常用的钩子

| 写法 | 什么时候触发 |
| --- | --- |
| `@filter.command("名字")` | 用户发 `/名字` |
| `@filter.event_message_type(filter.EventMessageType.ALL)` | 每条消息都过一遍（自己判断要不要管） |
| `@filter.on_llm_request()` | 模型请求前，可以往 prompt 里塞东西（`req.system_prompt += ...`） |
| `@filter.on_decorating_result()` | 模型回复之后、发出去之前，能改文本/换语音 |
| `@filter.llm_tool(name="工具名")` | 注册成"她能主动调用的工具" |

## 3. 回话的几种方式

```python
yield event.plain_result("纯文本")
chain = MessageChain([Plain("文字")])
await self.context.send_message(event.unified_msg_origin, chain)   # 主动发（可以在别的任务里）
```

## 4. 存数据

```python
from astrbot.core.utils.astrbot_path import get_astrbot_data_path
import json, pathlib

path = pathlib.Path(get_astrbot_data_path()) / "plugin_data" / "dafeiyu_hello" / "state.json"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps({"n": 1}, ensure_ascii=False), encoding="utf-8")
```

## 5. 定时任务

```python
import asyncio

@filter.on_astrbot_loaded()
async def _start(self):
    asyncio.create_task(self._loop())

async def _loop(self):
    while True:
        await asyncio.sleep(600)
        logger.info("[hello] tick")
```

## 6. 她已有的可复用模块（`qq/scripts/`，插件里 `sys.path.insert` 就能 import）

| 模块 | 能干什么 |
| --- | --- |
| `bili_api` | 点赞/收藏/评论/回复/发动态（cookie 自动取） |
| `bili_web` | 控制 Edge：开标签页、滚动推荐流、读页面 |
| `bili_understand` | 抓标题/简介/字幕/弹幕/热评 |
| `bili_msg` | 谁回了她、谁 @ 了她 |
| `phone` | （旧）ADB 控制模拟器，已不用于B站 |

## 7. 写插件的建议顺序

1. 先想清楚触发方式：命令？定时？还是模型工具？
2. 在 `main.py` 里写最小可跑版本（能 `yield event.plain_result("OK")` 就算成功）
3. 放到 `astrbot/data/plugins/` 下 → 重启 AstrBot → 看日志有没有 `[Core] [INFO] ... 加载插件`
4. 跑通了再加功能，别一次写 500 行

## 7.5 写完了怎么让它生效

你有 `restart_astrbot` 这个工具，但**它只是申请**，主人点头才真的重启：

```
plugin_scaffold → 写代码 → restart_astrbot(reason="新插件写完了")
→ 你："我想重启一下，主人同意就发 /确认重启"
→ 主人发 /确认重启 → 断线十几秒 → 回来时插件就加载上了
```

主人也可以发 `/取消重启` 驳回。申请 30 分钟内有效，重启有 5 分钟冷却。

## 8. 常见坑

- 目录名不能有中文、空格
- `metadata.yaml` 缩进错一格就不认
- 方法忘了写 `self` / 忘了 `yield`，插件不报错但没反应
- 在异步函数里用 `time.sleep()` 会卡住整个机器人 —— 用 `await asyncio.sleep()`
- 改完插件必须重启 AstrBot 才生效（除了 `plugin_data` 里的 json）
