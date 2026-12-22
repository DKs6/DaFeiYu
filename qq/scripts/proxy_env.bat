@echo off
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
