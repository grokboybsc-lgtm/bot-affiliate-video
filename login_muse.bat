@echo off
chcp 65001 >nul
title Dang nhap & Bat Urban VPN Muse.ai
cd /d "%~dp0"
echo =========================================================
echo       DANG MO GOOGLE CHROME RIENG CHO MUSE.AI (CONG 9222)
echo =========================================================
echo.
python -c "from modules.muse_automation import launch_muse_chrome_window; launch_muse_chrome_window()"
pause
