@echo off
title Í£Ö¹´ó·ÊÓã
echo ÕýÔÚÍ£Ö¹ AstrBot / NapCat / QQ ...
taskkill /F /IM NapCatWinBootMain.exe >nul 2>&1
taskkill /F /IM QQ.exe >nul 2>&1
taskkill /F /IM astrbot.exe >nul 2>&1
taskkill /F /IM python.exe /FI "WINDOWTITLE eq AstrBot*" >nul 2>&1
echo ÒÑÍ£Ö¹¡£
timeout /t 2 /nobreak >nul
