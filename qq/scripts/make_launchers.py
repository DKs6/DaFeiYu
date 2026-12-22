"""Generate the user-facing .bat launchers as GBK + CRLF (Chinese Windows safe)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FILES: dict[str, str] = {}


FILES["启动弗洛洛语音.bat"] = r"""@echo off
title 弗洛洛音色 TTS (GPT-SoVITS)
cd /d "%~dp0gsvi\GPT-SoVITS-main"
echo 清理占用 9880 的旧进程...
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":9880" ^| findstr "LISTENING"') do (
    taskkill /F /PID %%p >nul 2>&1
)
echo 启动本地 GPT-SoVITS（弗洛洛音色），加载模型约 40-60 秒...
set "PATH=%~dp0bin;%PATH%"
set "HF_HOME=%~dp0.cache\hf"
set "HF_ENDPOINT=https://hf-mirror.com"
set "NO_PROXY=*"
"%~dp0gsvi\.venv\Scripts\python.exe" -u api_v2.py -c GPT_SoVITS/configs/tts_infer.yaml -a 127.0.0.1 -p 9880
echo.
echo GSVI 已退出，exit=%ERRORLEVEL%
pause
"""


FILES["启动QQ大肥鱼.bat"] = r"""@echo off
title 大肥鱼 QQ Bot
cd /d "%~dp0"
echo ==========================================
echo    大肥鱼 QQ Bot 启动器
echo ==========================================
echo.
echo [1/4] 启动弗洛洛音色 TTS（GPT-SoVITS，加载模型 40-60 秒）
start "弗洛洛TTS" "%~dp0启动弗洛洛语音.bat"
timeout /t 5 /nobreak >nul
echo [2/4] 启动 AstrBot  ... 控制台 http://127.0.0.1:6185
echo        （先裁剪过大的聊天记录，避免请求体超限）
"%~dp0astrbot\.venv\Scripts\python.exe" "%~dp0scripts\trim_conversations.py" --apply >nul 2>&1
set "PATH=%~dp0bin;%PATH%"
call "%~dp0scripts\proxy_env.bat"
start "AstrBot" /D "%~dp0astrbot" "%~dp0astrbot\.venv\Scripts\astrbot.exe" run
timeout /t 8 /nobreak >nul
echo [3/4] 启动 NapCat + QQ ...
start "NapCat + QQ" "%~dp0scripts\napcat_run.bat" -q 1647881238
timeout /t 6 /nobreak >nul
echo [4/4] 打开 AstrBot 控制台
start "" http://127.0.0.1:6185
echo.
echo 完成。
echo   - QQ 登录窗口出来后扫码登录（小号！）
echo   - 登录后 NapCat 会自动连上 AstrBot（反向 WS 6199）
echo   - 在群里 @ 大肥鱼 或者私聊它就能说话
echo.
echo 这个窗口可以直接关掉，服务在另外两个窗口里跑。
echo 要停止服务请双击 停止大肥鱼.bat
pause
"""


FILES["启动B站浏览器.bat"] = r"""@echo off
title B站网页版（带调试端口）
cd /d "%~dp0"
echo 用 Edge 打开B站网页版，并开启 9222 调试端口。
echo   - 登录态保存在 qq\bili_profile，第一次扫码登录一次，以后不用再登
echo   - 这个窗口可以最小化，但别关浏览器（关了她就没"电脑版B站"用了）
echo.
set "EDGE=C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if not exist "%EDGE%" set "EDGE=C:\Program Files\Microsoft\Edge\Application\msedge.exe"
if not exist "%EDGE%" (
    echo 找不到 Edge，请先安装 Microsoft Edge
    pause
    exit /b 1
)
start "" "%EDGE%" --remote-debugging-port=9222 --user-data-dir="%LOCALAPPDATA%\DaFeiYu\bili_profile" --no-first-run --no-default-browser-check https://www.bilibili.com
echo 已启动，等浏览器打开就能让她刷B站了。
timeout /t 4 /nobreak >nul
"""


FILES["启动QQ快速登录.bat"] = r"""@echo off
title 启动 QQ（快速登录）
cd /d "%~dp0"
if "%~1"=="" (
    set "UIN=1647881238"
) else (
    set "UIN=%~1"
)
echo 用已保存的登录态快速登录 QQ %UIN%（不用扫码）
echo 如果提示登录失效，改成双击 启动QQ.bat 扫码一次，之后就能继续快速登录。
echo.
call "%~dp0scripts\napcat_run.bat" -q %UIN%
"""


FILES["设置B站Cookie.bat"] = r"""@echo off
chcp 65001 >nul
title Bilibili cookie setup
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
"%~dp0astrbot\.venv\Scripts\python.exe" -u "%~dp0scripts\set_bili_cookie.py"
echo.
pause
"""


FILES["启动QQ.bat"] = r"""@echo off
title 启动 QQ + NapCat
cd /d "%~dp0"
echo 只启动 NapCat + QQ（AstrBot 已经在跑的时候用这个）。
echo 会自动关掉已在运行的 QQ，并申请管理员权限（UAC 请点“是”）。
echo.
start "NapCat + QQ" "%~dp0scripts\napcat_run.bat" -q 1647881238
echo.
echo NapCat 窗口里会打印登录二维码 / 登录提示，扫码即可。
pause
"""


FILES["重启AstrBot.bat"] = r"""@echo off
title 重启 AstrBot
cd /d "%~dp0"
echo 只重启 AstrBot（QQ / NapCat 不动，登录状态保留）。
taskkill /F /IM astrbot.exe >nul 2>&1
timeout /t 2 /nobreak >nul
set "PATH=%~dp0bin;%PATH%"
call "%~dp0scripts\proxy_env.bat"
start "AstrBot" /D "%~dp0astrbot" "%~dp0astrbot\.venv\Scripts\astrbot.exe" run
echo 已启动，等 10 秒开控制台...
timeout /t 10 /nobreak >nul
start "" http://127.0.0.1:6185
echo.
echo 改人设 / 改插件配置之后，用这个脚本重启才生效。
pause
"""


FILES["scripts/proxy_env.bat"] = r"""@echo off
rem 给 Edge TTS 找一个能用的本机 HTTP 代理。
rem 直连 speech.platform.bing.com 在这台机器上只有 ~20% 成功率，走 VPN 代理 5/5 成功。
set "DAFEIYU_PROXY="
call :try 10808
call :try 7890
call :try 10809
call :try 1080
call :try 8080
goto :apply

:try
if defined DAFEIYU_PROXY goto :eof
netstat -ano | findstr /C:"127.0.0.1:%1" >nul 2>&1
if not errorlevel 1 set "DAFEIYU_PROXY=http://127.0.0.1:%1"
goto :eof

:apply
if defined DAFEIYU_PROXY (
    set "https_proxy=%DAFEIYU_PROXY%"
    set "http_proxy=%DAFEIYU_PROXY%"
    echo [proxy] Edge TTS 走 %DAFEIYU_PROXY%
) else (
    echo [proxy] 没检测到本机代理，Edge TTS 直连（成功率低，语音可能时好时坏）
)
"""


FILES["停止大肥鱼.bat"] = r"""@echo off
title 停止大肥鱼
echo 正在停止 AstrBot / NapCat / QQ ...
taskkill /F /IM NapCatWinBootMain.exe >nul 2>&1
taskkill /F /IM QQ.exe >nul 2>&1
taskkill /F /IM astrbot.exe >nul 2>&1
taskkill /F /IM python.exe /FI "WINDOWTITLE eq AstrBot*" >nul 2>&1
echo 已停止。
timeout /t 2 /nobreak >nul
"""


FILES["设置APIKey.bat"] = r"""@echo off
title 设置 DeepSeek API Key
cd /d "%~dp0"
echo ==========================================
echo    给大肥鱼填 DeepSeek API Key
echo ==========================================
echo.
echo 去 https://platform.deepseek.com/api_keys 创建，形如 sk-xxxxxxxx
echo 注意：Key 只会写进本机 astrbot\data\cmd_config.json，别发给别人。
echo.
set /p KEY=粘贴 API Key 然后回车:
if "%KEY%"=="" (
  echo 没有输入，已取消。
  pause
  exit /b 1
)
"%~dp0astrbot\.venv\Scripts\python.exe" "%~dp0scripts\configure_astrbot.py" --api-key "%KEY%"
echo.
echo 配置已写入。请重启大肥鱼生效：先 停止大肥鱼.bat，再 启动QQ大肥鱼.bat
pause
"""


FILES["修复QQ.bat"] = r"""@echo off
title 修复 / 重装 QQ
cd /d "%~dp0"
echo 如果 QQ 提示“文件已损坏，请重新安装QQ”，用这个脚本重装。
echo 安装程序：downloads\QQ_9.9.33_x64.exe（NapCat 4.18.38 对应的版本）
echo.
echo 先关掉 QQ / NapCat ...
taskkill /F /IM NapCatWinBootMain.exe >nul 2>&1
taskkill /F /IM QQ.exe >nul 2>&1
echo.
if not exist "%~dp0downloads\QQ_9.9.33_x64.exe" (
  echo 找不到安装包，请先下载 QQ_9.9.33_x64.exe 放到 downloads 目录。
  pause
  exit /b 1
)
echo 即将以管理员身份运行安装程序，请在 UAC 弹窗里点“是”。
powershell -NoProfile -Command "Start-Process -FilePath '%~dp0downloads\QQ_9.9.33_x64.exe' -Verb RunAs"
echo.
echo 装完再双击 启动QQ大肥鱼.bat。
pause
"""


FILES["自检.bat"] = r"""@echo off
title 大肥鱼自检
cd /d "%~dp0"
"%~dp0astrbot\.venv\Scripts\python.exe" "%~dp0scripts\selfcheck.py"
echo.
pause
"""


FILES["scripts/napcat_run.bat"] = r"""@echo off
title NapCat
cd /d "%~dp0..\napcat"
chcp 65001 >nul

rem QQ 在这台机器上非管理员启动会崩在 QQNT.dll（0x80000003），NapCat 官方 launcher.bat
rem 也要求管理员，所以这里先提权再干活。
net session >nul 2>&1
if errorlevel 1 (
    echo 需要管理员权限，正在弹 UAC，请点“是”...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '%*' -Verb RunAs"
    exit /b
)

echo 先关掉已经在运行的 QQ（避免单实例冲突）...
taskkill /F /IM QQ.exe >nul 2>&1
timeout /t 2 /nobreak >nul

set "NAPCAT_PATCH_PACKAGE=%cd%\qqnt.json"
set "NAPCAT_LOAD_PATH=%cd%\loadNapCat.js"
set "NAPCAT_INJECT_PATH=%cd%\NapCatWinBootHook.dll"
set "NAPCAT_LAUNCHER_PATH=%cd%\NapCatWinBootMain.exe"
set "NAPCAT_MAIN_PATH=%cd%\napcat.mjs"

set "QQEXE="
for /f "tokens=2*" %%a in ('reg query "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\QQ" /v UninstallString 2^>nul') do (
    for %%b in ("%%~b") do set "QQEXE=%%~dpbbQQ.exe"
)
if not exist "%QQEXE%" set "QQEXE=C:\Program Files\Tencent\QQNT\QQ.exe"
if not exist "%QQEXE%" (
    echo 找不到 QQ.exe，先装 QQ：https://im.qq.com/pcqq
    pause
    exit /b 1
)

echo 使用 QQ: %QQEXE%
if "%~1"=="" (
    echo 启动 NapCat（QQ 会跟着起来，扫码登录即可）...
) else (
    echo 快速登录 QQ %~1（用已保存的登录态，不用扫码）...
)
echo.
NapCatWinBootMain.exe "%QQEXE%" "%NAPCAT_INJECT_PATH%" %*
echo.
echo NapCat 已退出，exit=%ERRORLEVEL%
echo 如果 QQ 弹“文件已损坏”，先跑 修复QQ.bat
pause
"""


def main() -> int:
    for rel, text in FILES.items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        data = text.replace("\n", "\r\n").encode("gbk", errors="replace")
        path.write_bytes(data)
        print(f"wrote {path.relative_to(ROOT)} ({len(data)} bytes, gbk)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
