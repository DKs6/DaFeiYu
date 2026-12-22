# B站 功能

B站 相关代码、插件实现和运行状态都在这个目录，QQ 那边只留一个加载器。

## 代码

| 位置 | 作用 |
| --- | --- |
| `scripts/bili_api.py` | 直接调 B站 接口（点赞/收藏/评论/动态、WBI 签名） |
| `scripts/bili_web.py` | 走 Edge 浏览器（CDP）：刷推荐流、界面发评论 |
| `scripts/bili_understand.py` | 看懂视频：字幕/弹幕/热评/简介 |
| `scripts/bili_style.py` | 八股句检测、改写提示词 |
| `scripts/bili_sticker.py` | 大肥鱼表情包（评论静态图、动态 GIF） |
| `scripts/bili_msg.py` | 回复/@ 消息解析 |
| `scripts/bili_status.py` | 账号状态、风控冷却 |
| `_dev/probe_*.py` / `_dev/test_*.py` | 调试用的一次性脚本（见 [`_dev/README.md`](_dev/README.md)） |
| `_dev/smoke_loader.py` | 插件加载冒烟测试，改完 plugin 跑一次 |
| `plugin/bili_plugin.py` | 插件入口：生命周期、session 循环、主动搭话、回复巡检（约 990 行） |
| `plugin/parts/report.py` | 日报 / 日记 / 简报 |
| `plugin/parts/feed.py` | 选片、推荐流、关键词、收藏、偏好与评分 |
| `plugin/parts/commands.py` | 所有 `/命令` 与给模型用的工具 |
| `plugin/parts/write.py` | 风控判定、评论配额、实际发评论 |
| `plugin/parts/store.py` | 配置读写、记忆库、草稿、待处理队列 |

插件入口在 `../qq/astrbot/data/plugins/dafeiyu_bili/main.py`，只是个加载器：

```python
_IMPL = Path(__file__).resolve().parents[5] / "bili" / "plugin" / "bili_plugin.py"
```

### parts/ 为什么不是 import 的

`bili_plugin.py` 用 exec 把 `parts/*.py` 拼进自己的命名空间：

```python
for _part in ("report", "store", "feed", "write", "commands"):
    exec(compile(...), globals())
```

因为 AstrBot 是按 `handler.__module__` 去 `star_map` 里找插件的
（`astrbot/core/star/base.py`、`context.py`）。如果改成 `import parts.feed`，
方法们的 `__module__` 会变成 `parts.feed`，`/刷b站` 之类的命令会**静默失效**——
插件照样加载成功，就是不响应。

所以 `parts/` 必须和 `bili_plugin.py` 放在一起部署，单独拷入口文件会崩。
改完任何一个 part，跑一下 `python bili/_dev/smoke_loader.py` 就能确认没拆坏。

## 运行状态

| 文件 | 说明 |
| --- | --- |
| `bili_tab.json` | 浏览器标签跟踪（targetId） |
| `../self/persona.md` | 人设（B站 侧也读这一份，不再保留副本） |
| `bili_stickers.json` / `bili_stickers_gif.json` | 表情包缓存 |
| `stickers_static/` | 静态表情素材 |
| `bili_profile/` | Edge 登录态旧副本 |

> 实际在用的浏览器 profile 是 `%LOCALAPPDATA%\DaFeiYu\bili_profile`，
> 由 `启动B站浏览器.bat` 指定；这里的副本可以删。

## 产出

| 位置 | 内容 |
| --- | --- |
| `../self/notes/YYYY-MM-DD.md` | 她每天的本子（看了什么、学到什么、日记） |
| `../qq/docs/ft-proofread.*` | 微调语料校对表（与 B站 无关，顺带记在这） |

## 运行前提

1. `启动B站浏览器.bat` —— 起 Edge 调试实例（9222，独立 profile）
2. AstrBot 在跑，`dafeiyu_bili` 插件已加载（加载器会去 `bili/plugin/` 找实现）
3. 当前状态：**只读 + 写冻结**（`read_only: true`，`write_frozen_until` 到 10-30）

## 常用指令

```
/刷b站    /停    /笔记    /草稿    /学到什么
```

## 注意

账号「爱乱跑的大肥鱼」曾触发 B站 强制实名核验，登录态失效过。
实名并重新登录之前，所有写操作保持冻结，只做只读学习。
