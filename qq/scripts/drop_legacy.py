"""删除 legacy/：先把里面唯一有留存价值的东西（最早那版人设）收进 self/persona_history。"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent.parent      # DaFeiYu
LEGACY = ROOT / "legacy"
HISTORY = ROOT / "self" / "persona_history"


def main() -> int:
    old_persona = LEGACY / "docs" / "persona-大肥鱼.txt"
    if old_persona.exists():
        text = old_persona.read_text(encoding="utf-8", errors="replace")
        target = HISTORY / "0000-legacy-最早版本.txt"
        HISTORY.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_text(text, encoding="utf-8")
            print(f"保留最早人设 → self/persona_history/{target.name}（{len(text)} 字）")
    # 备份说明文档已经复制到 bili/旧版QQ接入说明.md，这里不再重复
    if LEGACY.exists():
        shutil.rmtree(LEGACY, ignore_errors=True)
        print("已删除 legacy/")
    else:
        print("legacy/ 不存在")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
