"""更新目录说明：legacy 已删除。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent.parent
P = ROOT / "目录说明.md"


def main() -> int:
    t = P.read_text(encoding="utf-8")
    t = t.replace("""├─ self/       大肥鱼本身：人设、日记本、记忆库（QQ 和 B站 共用）
├─ legacy/     大肥鱼旧版 Python 实现（归档，不参与运行）
└─ 目录说明.md""",
                  """├─ self/       大肥鱼本身：人设、日记本、记忆库（QQ 和 B站 共用）
└─ 目录说明.md""")
    t = t.replace("""## legacy/ —— 旧版实现（归档）

早期纯 Python 写的大肥鱼（`dafeiyu/` 包），已被 AstrBot 方案取代，仅供查阅。

""", "")
    t = t.replace("""## 已删除

桌宠（`pet/`、`shots/`、`启动桌宠.bat`、`构建桌宠.bat`、`.dotnet/`、`.nuget/`）按要求清理。""",
                  """## 已删除

- 桌宠：`pet/`、`shots/`、`启动桌宠.bat`、`构建桌宠.bat`、`.dotnet/`、`.nuget/`
- 旧版 Python 实现：`legacy/`（其中最早那版 556 字人设已存入 `self/persona_history/0000-legacy-最早版本.txt`）""")
    P.write_text(t, encoding="utf-8")
    print("目录说明已更新")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
