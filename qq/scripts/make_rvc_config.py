"""给 RVC 训练写 logs/<exp>/config.json（WebUI 本来会写，CLI 要自己补）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "qq" / "rvc" / "repo"
EXP = "fururu32"
TEMPLATE = REPO / "configs" / "v2" / "32k.json"


def main() -> int:
    conf = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    out = REPO / "logs" / EXP / "config.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(conf, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"写入 {out}（模板 {TEMPLATE.name}）")
    print("采样率", conf["data"]["sampling_rate"], "| 特征维度", conf["model"].get("inter_channels"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
