"""把启动脚本写成 CRLF + 纯 ASCII，避免 cmd 解析和编码问题。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
BAT = ROOT / "qq" / "启动新语音.bat"

LINES = [
    "@echo off",
    "chcp 65001 >nul",
    "title DaFeiYu Voice (CosyVoice3 + RVC)",
    'cd /d "%~dp0"',
    "set HF_HOME=%~dp0cosyvoice\\.hf",
    "set HF_HUB_DISABLE_SYMLINKS_WARNING=1",
    "echo.",
    "echo [DaFeiYu] starting voice service on port 9882 ...",
    "echo model load takes about 20-50 seconds, then each line 20-40 seconds.",
    "echo close this window to stop the service.",
    "echo.",
    '"%~dp0rvc\\.venv310\\Scripts\\python.exe" "%~dp0scripts\\voice_service.py" --port 9882',
    "pause",
]


def main() -> int:
    text = "\r\n".join(LINES) + "\r\n"
    BAT.write_text(text, encoding="utf-8", newline="")
    raw = BAT.read_bytes()
    print(f"写入 {BAT}")
    print("字节数", len(raw), "| CRLF:", raw.count(b"\r\n"), "| 裸 LF:", raw.count(b"\n") - raw.count(b"\r\n"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
