@echo off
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
