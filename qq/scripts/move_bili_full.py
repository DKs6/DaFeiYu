"""把 B站 功能整体搬到 DaFeiYu/bili/：脚本、状态、插件实现，全部改好路径。

    python qq/scripts/move_bili_full.py --dry-run
    python qq/scripts/move_bili_full.py
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

QQ = Path(__file__).resolve().parent.parent          # DaFeiYu/qq
BILI = QQ.parent / "bili"
SRC_SCRIPTS = QQ / "scripts"
DST_SCRIPTS = BILI / "scripts"
PLUGIN_DIR = QQ / "astrbot" / "data" / "plugins" / "dafeiyu_bili"
PLUGIN_IMPL = BILI / "plugin" / "bili_plugin.py"

SCRIPT_GLOBS = ["bili_*.py", "set_bili_cookie.py", "check_profile_cookies.py",
                "copy_profile_cookies.py", "probe_bili_*.py"]
MOVE_ITEMS = ["bili_stickers.json", "bili_stickers_gif.json", "bili_tab.json",
              "bili_profile", "stickers_static"]

ROOT_LINE = re.compile(r'^ROOT = Path\(__file__\)\.resolve\(\)\.parent\.parent.*$', re.M)

SHIM = '''"""B站 插件入口 —— 实现已经搬到 DaFeiYu/bili/plugin/，这里只是加载器。"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_IMPL = Path(__file__).resolve().parents[5] / "bili" / "plugin" / "bili_plugin.py"
_spec = importlib.util.spec_from_file_location("dafeiyu_bili_impl", _IMPL)
_mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _mod
_spec.loader.exec_module(_mod)

BiliWatcher = _mod.BiliWatcher
'''


def patch_script(text: str) -> str:
    if "QQ_ROOT =" not in text:
        text = ROOT_LINE.sub(
            'ROOT = Path(__file__).resolve().parent.parent          # DaFeiYu/bili\n'
            'QQ_ROOT = ROOT.parent / "qq"', text, count=1)
    text = text.replace('ROOT / "astrbot"', 'QQ_ROOT / "astrbot"')
    return text


def patch_plugin(text: str) -> str:
    old = 'QQ_ROOT = Path(__file__).resolve().parents[4]\nsys.path.insert(0, str(QQ_ROOT / "scripts"))'
    new = ('BILI_ROOT = Path(__file__).resolve().parents[1]          # DaFeiYu/bili\n'
           'QQ_ROOT = BILI_ROOT.parent / "qq"\n'
           'sys.path.insert(0, str(BILI_ROOT / "scripts"))\n'
           'sys.path.insert(0, str(QQ_ROOT / "scripts"))')
    if old not in text:
        raise SystemExit("插件里没找到路径片段，先看看 main.py 头部")
    return text.replace(old, new)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    DST_SCRIPTS.mkdir(parents=True, exist_ok=True)
    PLUGIN_IMPL.parent.mkdir(parents=True, exist_ok=True)

    files: list[Path] = []
    for pat in SCRIPT_GLOBS:
        files.extend(sorted(SRC_SCRIPTS.glob(pat)))
    print(f"脚本 {len(files)} 个：" + "、".join(f.name for f in files))
    for f in files:
        text = f.read_text(encoding="utf-8")
        new = patch_script(text)
        if args.dry_run:
            print(f"  {f.name}: {'改路径' if new != text else '不用改'}")
            continue
        (DST_SCRIPTS / f.name).write_text(new, encoding="utf-8")
        f.unlink()

    for name in MOVE_ITEMS:
        src, dst = QQ / name, BILI / name
        if not src.exists():
            print(f"  跳过 {name}（不存在）")
            continue
        if args.dry_run:
            print(f"  将移动 {name}")
            continue
        if dst.exists():
            print(f"  跳过 {name}（目标已存在）")
            continue
        shutil.move(str(src), str(dst))
        print(f"  移动 {name}")

    # 插件实现搬家 + 留 shim
    if args.dry_run:
        print("  插件：实现 → bili/plugin/bili_plugin.py，main.py 改成加载器")
        return 0
    impl_text = patch_plugin((PLUGIN_DIR / "main.py").read_text(encoding="utf-8"))
    PLUGIN_IMPL.write_text(impl_text, encoding="utf-8")
    (PLUGIN_DIR / "main.py").write_text(SHIM, encoding="utf-8")
    print(f"  插件实现 → {PLUGIN_IMPL.relative_to(QQ.parent)}")
    print("  插件入口 main.py 已换成加载器")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
