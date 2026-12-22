@echo off
title 大肥鱼 QQ Bot
cd /d "%~dp0"
echo ==========================================
echo    大肥鱼 QQ Bot 启动器
echo ==========================================
echo.
echo [1/4] 启动新语音（CosyVoice2 + RVC，加载模型约 20-50 秒）
start "新语音" "%~dp0启动新语音.bat"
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
