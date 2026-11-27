@echo off
chcp 65001 >nul
title Đăng nhập TikTok - Thời Trang Nữ

echo ======================================================================
echo    ĐANG MỞ TRÌNH DUYỆT CHROME ĐỂ QUÉT MÃ QR TIKTOK
echo ======================================================================
echo.
echo 1. Đang dọn dẹp các tiến trình bị kẹt...
taskkill /F /IM chrome.exe /T >nul 2>&1
timeout /t 1 /nobreak >nul

del /F /Q "D:\Projects\bot aff\social_profiles\tiktok_thoi_trang\lockfile" >nul 2>&1
del /F /Q "D:\Projects\bot aff\social_profiles\tiktok_thoi_trang\SingletonLock" >nul 2>&1
del /F /Q "D:\Projects\bot aff\social_profiles\tiktok_thoi_trang\SingletonCookie" >nul 2>&1
del /F /Q "D:\Projects\bot aff\social_profiles\tiktok_thoi_trang\SingletonSocket" >nul 2>&1

echo 2. Đang khởi chạy Google Chrome...
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9232 --user-data-dir="D:\Projects\bot aff\social_profiles\tiktok_thoi_trang" --disable-blink-features=AutomationControlled --start-maximized "https://www.tiktok.com/login"

echo.
echo ======================================================================
echo   TRÌNH DUYỆT CHROME ĐÃ ĐƯỢC MỞ TRÊN MÀN HÌNH!
echo   👉 Bạn hãy dùng app TikTok trên điện thoại để quét mã QR nhé.
echo   👉 Quét xong bạn có thể tắt hoặc để nguyên cửa sổ Chrome đều được.
echo ======================================================================
echo.
pause
