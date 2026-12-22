@echo off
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
