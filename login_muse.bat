@echo off
chcp 65001 >nul
title Dang nhap Muse.ai (Profile rieng)
cd /d "%~dp0"
echo =========================================================
echo       MO GOOGLE CHROME RIENG CHO MUSE.AI (CONG 9222)
echo =========================================================
echo.
echo Huong dan:
echo   1. Bat VPN tren trinh duyet (neu can) truoc khi dang nhap.
echo   2. Dang nhap vao Muse.ai (giu cua so nay neu dung Extension VPN).
echo.
set "CHROME_EXE=C:\Program Files\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME_EXE%" set "CHROME_EXE=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
start "" "%CHROME_EXE%" --remote-debugging-port=9222 --user-data-dir="%~dp0muse_profile" --disable-blink-features=AutomationControlled --no-first-run --no-default-browser-check --start-maximized "https://muse.ai/library/media?view=video"
