"""把插件入口改成「在原模块命名空间里 exec 实现文件」，这样 AstrBot 才能正确绑定处理器。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SHIM = '''"""B站 插件入口 —— 实现放在 DaFeiYu/bili/plugin/bili_plugin.py。

为什么用 exec 而不是 import：
AstrBot 按「处理器函数的 __module__」绑定实例，import 进来的实现模块
名字对不上，钩子会以未绑定方式被调用（missing self）。把实现源码在本模块
命名空间里执行，类与函数的 __module__ 就是本入口模块，绑定才正确。
"""

from __future__ import annotations

import sys
from pathlib import Path

_IMPL = Path(__file__).resolve().parents[5] / "bili" / "plugin" / "bili_plugin.py"
_src = _IMPL.read_text(encoding="utf-8")
_prev_file = globals().get("__file__")
globals()["__file__"] = str(_IMPL)      # 让实现里的 Path(__file__) 指向 bili/plugin/
exec(compile(_src, str(_IMPL), "exec"), globals())
globals()["__file__"] = _prev_file
'''


def main() -> int:
    target = (Path(__file__).resolve().parent.parent / "astrbot" / "data" / "plugins"
              / "dafeiyu_bili" / "main.py")
    target.write_text(SHIM, encoding="utf-8")
    print("已重写 shim:", target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
