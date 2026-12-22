"""冒烟测试：模拟 AstrBot 的 exec loader，确认插件还能正常加载。

为什么需要它：bili_plugin.py 被拆成了多个 part 文件，用 exec 拼进同一命名空间。
这种拆法一旦顺序错了、或者谁把 exec 改成 import，命令会**静默失效**
（插件加载成功，但 /刷b站 之类的指令不再响应），很难当场发现。

跑法：
    python bili/_dev/smoke_loader.py

检查项：
1. exec 不抛异常（ReportMixin 等 part 在类定义前已就位）
2. BiliWatcher.__module__ == 入口模块名（AstrBot 用这个键查 star_map）
3. 每个方法的 __module__ 都是入口模块名
4. 方法一个都不能丢（新增允许——加功能时本来就会多方法）
"""
from __future__ import annotations

import inspect
import subprocess
import sys
import types
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"
REPO = PLUGIN.parent.parent


def _pkg(name, **attrs):
    m = types.ModuleType(name)
    m.__path__ = []
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m


class _FilterProxy:
    """既能当装饰器工厂（filter.command("x")），也能当属性链（filter.Permission.ADMIN）。"""

    def __getattr__(self, name):
        return _FilterProxy()

    def __call__(self, *args, **kwargs):
        def deco(fn):
            return fn
        return deco


class _Logger:
    def __getattr__(self, name):
        return lambda *a, **k: None


class Star:
    def __init__(self, context=None, config=None):
        self.context = context


class Context:
    pass


class AstrMessageEvent:
    pass


class MessageChain:
    def __init__(self, *a, **k):
        pass


class Plain:
    def __init__(self, *a, **k):
        pass


logger = _Logger()
astrbot = _pkg("astrbot")
api = _pkg("astrbot.api", logger=logger)
_pkg("astrbot.api.event", AstrMessageEvent=AstrMessageEvent,
     MessageChain=MessageChain, filter=_FilterProxy())
_pkg("astrbot.api.message_components", Plain=Plain)
_pkg("astrbot.api.star", Context=Context, Star=Star)
_pkg("astrbot.core")
_pkg("astrbot.core.utils")
_pkg("astrbot.core.utils.astrbot_path",
     get_astrbot_data_path=lambda: "/tmp/dafeiyu-test")
astrbot.api = api


def load(src: str, modname: str):
    # 模拟 dafeiyu_bili/main.py：把实现 exec 进入口模块的命名空间
    ns = {"__name__": modname, "__file__": str(PLUGIN / "bili_plugin.py")}
    exec(compile(src, str(PLUGIN / "bili_plugin.py"), "exec"), ns)
    return ns


def method_map(cls):
    return {k: v for k, v in inspect.getmembers(cls, predicate=inspect.isfunction)
            if not k.startswith("__")}


def main() -> int:
    old_src = subprocess.run(
        ["git", "show", "HEAD:bili/plugin/bili_plugin.py"],
        cwd=str(REPO), capture_output=True, text=True, encoding="utf-8").stdout
    new_src = (PLUGIN / "bili_plugin.py").read_text(encoding="utf-8")

    old = load(old_src, "dafeiyu_bili.main")
    new = load(new_src, "dafeiyu_bili.main")

    mo, mn = method_map(old["BiliWatcher"]), method_map(new["BiliWatcher"])
    lost = sorted(set(mo) - set(mn))
    added = sorted(set(mn) - set(mo))
    print("旧方法:", len(mo), "新方法:", len(mn))
    print("丢失:", lost or "无")
    print("新增（允许）:", added or "无")
    print("BiliWatcher.__module__:", new["BiliWatcher"].__module__)

    bad = [k for k, v in mn.items()
           if getattr(v, "__module__", None) != "dafeiyu_bili.main"]
    print("__module__ 不是入口模块的成员:", bad or "无")

    # 丢方法 = exec 链路断了（命令会静默失效）；新增只是加功能，不算失败
    ok = not lost and not bad and new["BiliWatcher"].__module__ == "dafeiyu_bili.main"
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
