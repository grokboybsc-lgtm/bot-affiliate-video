@echo off
chcp 65001 >nul
title Đăng nhập TikTok bằng Cốc Cốc - Đồ Gia Dụng

echo ======================================================================
echo    ĐANG MỞ TRÌNH DUYỆT CỐC CỐC ĐỂ QUÉT MÃ QR TIKTOK
echo ======================================================================
echo.
echo 1. Đang dọn dẹp các tệp tạm...
del /F /Q "D:\Projects\bot aff\social_profiles\tiktok_gia_dung\lockfile" >nul 2>&1
del /F /Q "D:\Projects\bot aff\social_profiles\tiktok_gia_dung\SingletonLock" >nul 2>&1

echo 2. Đang khởi chạy Cốc Cốc...
start "" "C:\Program Files\CocCoc\Browser\Application\browser.exe" --remote-debugging-port=9231 --user-data-dir="D:\Projects\bot aff\social_profiles\tiktok_gia_dung" --disable-blink-features=AutomationControlled --start-maximized "https://www.tiktok.com/login"

echo.
echo ======================================================================
echo   TRÌNH DUYỆT CỐC CỐC ĐÃ ĐƯỢC MỞ TRÊN MÀN HÌNH!
echo   👉 Bạn hãy dùng app TikTok trên điện thoại để quét mã QR nhé.
echo ======================================================================
echo.
pause
