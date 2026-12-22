@echo off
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
