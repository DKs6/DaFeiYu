@echo off
chcp 65001 >nul
title 启动 NapCat + QQ
cd /d "%~dp0"
echo 只启动 NapCat + QQ。AstrBot 和语音请分别启动。
echo 首次运行可能弹 UAC，点“是”。
start "NapCat + QQ" "%~dp0scripts\napcat_run.bat" -q 1647881238
echo.
echo NapCat 起来后扫码登录；登录成功会自动连上 AstrBot（6199）。
pause
