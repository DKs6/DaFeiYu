# bili/_dev —— 一次性探针与手工验证脚本

这里的 26 个文件不是机器人运行时会加载的代码，是当初逆 B 站接口/UI 时留下的调试脚本。

| 前缀 | 数量 | 是什么 |
|---|---:|---|
| `probe_*` | 15 | 探页面 DOM、滚动容器、发评论/动态的按钮、消息中心……拿到选择器就结束使命 |
| `test_*` | 11 | 手工验证：表情包能不能发、动态 JSON 长什么样、推荐流能不能翻页 |

**为什么放在这里而不是删掉**：它们记录了 B 站页面最后一次可用的结构。哪天接口变了、要重新摸一遍，从这些文件里能直接看出当时用的是哪个 selector / 哪个 endpoint，比从头猜快得多。

**为什么放在 `bili/_dev/` 而不是 `bili/scripts/`**：这些脚本里普遍写着

```python
ROOT = Path(__file__).resolve().parent.parent   # → DaFeiYu/bili
sys.path.insert(0, str(ROOT / "scripts"))
```

放在 `scripts/` 的上一层同级目录，`parent.parent` 仍然解析到 `bili/`，所以**挪过来还能直接跑**，不用改任何一行。

运行方式（在项目根目录）：

```bash
python bili/_dev/probe_comment_ui.py
```

需要 Edge 调试实例的（`bili_web` 那类）先跑 `qq\启动B站浏览器.bat`。

> 这些脚本**不在 git 之外**，随时可以从历史里找回；真要长期保留某个，说明它其实是运维工具，应该挪回 `scripts/`。
