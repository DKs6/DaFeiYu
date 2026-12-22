"""改两个 bat 里残留的 B站 路径（cookie 脚本、profile 提示）。"""
from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

QQ = Path(__file__).resolve().parent.parent


def patch(name: str, pairs: list[tuple[str, str]]) -> None:
    p = QQ / name
    if not p.exists():
        print("缺文件:", name)
        return
    text = p.read_bytes().decode("gbk")
    for old, new in pairs:
        if old not in text:
            print(f"  {name}: 没找到 {old[:40]}")
            continue
        text = text.replace(old, new)
    p.write_bytes(text.encode("gbk"))
    print("已改:", name)


def main() -> int:
    patch("设置B站Cookie.bat", [
        ('"%~dp0scripts\\set_bili_cookie.py"',
         '"%~dp0..\\bili\\scripts\\set_bili_cookie.py"'),
    ])
    patch("启动B站浏览器.bat", [
        ("登录态存在 qq\\bili_profile", "登录态存在 %LOCALAPPDATA%\\DaFeiYu\\bili_profile"),
    ])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
