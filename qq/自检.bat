@echo off
title ДѓЗЪгуздМь
cd /d "%~dp0"
"%~dp0astrbot\.venv\Scripts\python.exe" "%~dp0scripts\selfcheck.py"
echo.
pause
