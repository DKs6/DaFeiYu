"""GSVI 删除后更新 README 文案。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "README.md"

PAIRS = [
    ("| 1 | `qq\\启动弗洛洛语音.bat` | GPT-SoVITS 语音服务（加载模型约 60 秒） | 9880 |",
     "| 1 | `qq\\启动新语音.bat` | CosyVoice2 + RVC 语音服务（加载约 20–50 秒） | 9882 |"),
    ("| `dafeiyu_voice` | 按需语音（GSVI 优先，失败降级 Edge）+ `say_voice` 工具 |",
     "| `dafeiyu_voice` | 按需语音（CosyVoice2+RVC，失败降级 Edge）+ `say_voice` 工具 |"),
    ("- 服务：`api_v2.py`，端口 9880，启动脚本 `启动弗洛洛语音.bat`（输出同时写 `qq/logs/gsvi.log`）\n- **微调权重**：`qq/gsvi/GPT-SoVITS-main/SoVITS_weights_v4/fururu_e8.pth`（744MB）",
     "- **GPT-SoVITS 已于 2026-10-26 删除**（换成 CosyVoice2 + RVC），下表是它当年的配置，留作记录"),
    ("- 参考库：`qq/gsvi/ref/lib/`，82 条（全部无 BGM）",
     "- 参考库：`qq/voice_refs/lib/`，82 条（全部无 BGM）"),
    ("| 插件 | `dafeiyu_voice` 自动优先走 9882，服务不在就退回 GSVI |",
     "| 插件 | `dafeiyu_voice` 自动优先走 9882，服务不在就退回 Edge TTS |"),
    ("> 不想用新语音：把 `dafeiyu_voice` 配置里的 `use_cosyvoice` 设成 false，就回到 GSVI。",
     "> 不想用新语音：把 `dafeiyu_voice` 配置里的 `use_cosyvoice` 设成 false，会退回 AstrBot 的 Edge TTS（GSVI 已删除，回不去了）。"),
    ("| 完全退回 GSVI 说话 | `dafeiyu_voice` 里 `use_cosyvoice = false` |",
     "| 退回 Edge TTS | `dafeiyu_voice` 里 `use_cosyvoice = false` |"),
    ("GSVI 只会「说」，不会「唱」。唱歌走 RVC：",
     "语音模型只会「说」，不会「唱」。唱歌走 RVC："),
    ("> 训练在 6GB 显存上跑 batch 4，占 5.4GB；训练期间别开 GSVI，会 OOM。",
     "> 训练在 6GB 显存上跑 batch 4，占 5.4GB；训练期间别开语音服务，会 OOM。"),
    ("| `run_gsvi.py` | 启动语音服务并把日志同时写文件 |\n", ""),
    ("| Python | AstrBot 自带 venv（3.12），GSVI 另有独立 venv |",
     "| Python | AstrBot 自带 venv（3.12），RVC/CosyVoice 共用 `qq/rvc/.venv310` |"),
]


def main() -> int:
    text = DOC.read_text(encoding="utf-8")
    missing = []
    for old, new in PAIRS:
        if old in text:
            text = text.replace(old, new)
        else:
            missing.append(old[:40])
    DOC.write_text(text, encoding="utf-8")
    print(f"已替换 {len(PAIRS) - len(missing)}/{len(PAIRS)} 处")
    for m in missing:
        print("未找到:", m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
