@echo off
chcp 65001 >nul
title DaFeiYu Voice (CosyVoice3 + RVC)
cd /d "%~dp0"
set HF_HOME=%~dp0cosyvoice\.hf
set HF_HUB_DISABLE_SYMLINKS_WARNING=1
echo.
echo [DaFeiYu] starting voice service on port 9882 ...
echo model load takes about 20-50 seconds, then each line 20-40 seconds.
echo close this window to stop the service.
echo.
"%~dp0rvc\.venv310\Scripts\python.exe" "%~dp0scripts\voice_service.py" --port 9882
pause
