"""更新文档：人设现在只有 self/persona.md 一份，旧的两处链接已删除。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent.parent      # DaFeiYu

OLD_SECTION = """### 人设文件：两处同一份

```
qq/persona-dafeiyu.txt   ←── 硬链接 ──→   bili/persona-当前人设.txt
```

两条路径指向同一个文件，**改任意一边两边同时变**，不存在“忘了同步”。

- 插件 `dafeiyu_memory.write_persona()` 写人设后还会调用 `sync_persona_mirror()`
  兜底（万一链接被某个编辑器“另存为”弄断了，也会把内容补上）。
- 链接断了就重新建：

```powershell
python qq\\scripts\\link_persona.py
```
"""

NEW_SECTION = """### 人设文件：只有一份

```
self/persona.md      ← 唯一主文件，QQ 和 B站 都读它
```

旧的两处路径（`qq/persona-dafeiyu.txt`、`bili/persona-当前人设.txt`）已删除，
插件常量、入库脚本、恢复脚本全部指向 `self/persona.md`。
"""


def main() -> int:
    p = ROOT / "目录说明.md"
    t = p.read_text(encoding="utf-8")
    t = t.replace(
        "| `self/persona.md` | 人设原文（**唯一主文件**，qq 和 bili 两处都是它的硬链接） |",
        "| `self/persona.md` | 人设原文（**唯一主文件**，QQ 和 B站 都读它） |")
    t = t.replace("| `qq/persona-dafeiyu.txt` | 指向 `self/persona.md` 的硬链接（兼容旧路径） |\n", "")
    if OLD_SECTION in t:
        t = t.replace(OLD_SECTION, NEW_SECTION)
    else:
        print("目录说明：没匹配到旧段落，只改了表格行")
    p.write_text(t, encoding="utf-8")

    b = ROOT / "bili" / "README.md"
    tb = b.read_text(encoding="utf-8")
    tb = tb.replace(
        "| `persona-当前人设.txt` | **与 `../qq/persona-dafeiyu.txt` 是同一个文件（硬链接）**，改任一处两边同步 |",
        "| `../self/persona.md` | 人设（B站 侧也读这一份，不再保留副本） |")
    b.write_text(tb, encoding="utf-8")

    q = ROOT / "qq" / "README.md"
    tq = q.read_text(encoding="utf-8")
    tq = tq.replace("直接改 `qq\\persona-dafeiyu.txt` 后跑", "直接改 `..\\self\\persona.md` 后跑")
    tq = tq.replace("大肥鱼（`persona-dafeiyu.txt`）", "大肥鱼（`../self/persona.md`）")
    q.write_text(tq, encoding="utf-8")

    print("文档已更新")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
