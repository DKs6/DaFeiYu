"""重写插件入口：用子类注册，保证 AstrBot 能识别 Star（实现仍在 bili/plugin/）。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SHIM = '''"""B站 插件入口 —— 实现放在 DaFeiYu/bili/plugin/bili_plugin.py。

这里只做两件事：加载实现模块、用子类让 AstrBot 完成 Star 注册。
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_IMPL = Path(__file__).resolve().parents[5] / "bili" / "plugin" / "bili_plugin.py"
_spec = importlib.util.spec_from_file_location("dafeiyu_bili_impl", _IMPL)
_mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _mod
_spec.loader.exec_module(_mod)


class BiliWatcher(_mod.BiliWatcher):
    """子类只为触发 Star 注册；逻辑全在 bili/plugin/bili_plugin.py。"""
'''


def main() -> int:
    target = Path(__file__).resolve().parent.parent / "astrbot" / "data" / "plugins" / "dafeiyu_bili" / "main.py"
    target.write_text(SHIM, encoding="utf-8")
    print("已重写:", target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
