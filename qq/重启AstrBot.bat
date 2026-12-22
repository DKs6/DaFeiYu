@echo off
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
echo 控制台请打开 http://127.0.0.1:6190（或双击 启动控制台.bat）
echo.
echo 改人设 / 改插件配置之后，用这个脚本重启才生效。
pause