"""GSVI 删除后：把“一键启动”脚本里的 GSVI 改成新语音服务。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
QQ = ROOT / "qq"
BAT = QQ / "启动QQ大肥鱼.bat"


def main() -> int:
    text = BAT.read_bytes().decode("gbk")
    pairs = [
        ('start "弗洛洛TTS" "%~dp0启动弗洛洛语音.bat"',
         'start "新语音" "%~dp0启动新语音.bat"'),
        ("[1/4] 启动弗洛洛音色 TTS（GPT-SoVITS，加载模型 40-60 秒）",
         "[1/4] 启动新语音（CosyVoice2 + RVC，加载模型约 20-50 秒）"),
    ]
    changed = 0
    for old, new in pairs:
        if old in text:
            text = text.replace(old, new)
            changed += 1
    BAT.write_bytes(text.encode("gbk"))
    print(f"已更新 {BAT.name}（{changed} 处）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
