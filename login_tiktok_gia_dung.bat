@echo off
chcp 65001 >nul
title Đăng nhập TikTok - TikTok Đồ Gia Dụng

echo ======================================================================
echo    ĐANG MỞ TRÌNH DUYỆT ĐỂ QUÉT MÃ QR TIKTOK: TikTok Đồ Gia Dụng
echo ======================================================================
echo.
echo 1. Đang dọn dẹp các tiến trình bị kẹt...
taskkill /F /IM chrome.exe /T >nul 2>&1
timeout /t 1 /nobreak >nul

del /F /Q "D:\Projects\bot aff\social_profiles\tiktok_gia_dung\lockfile" >nul 2>&1
del /F /Q "D:\Projects\bot aff\social_profiles\tiktok_gia_dung\SingletonLock" >nul 2>&1
del /F /Q "D:\Projects\bot aff\social_profiles\tiktok_gia_dung\SingletonCookie" >nul 2>&1
del /F /Q "D:\Projects\bot aff\social_profiles\tiktok_gia_dung\SingletonSocket" >nul 2>&1

echo 2. Đang khởi chạy trình duyệt...
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9231 --user-data-dir="D:\Projects\bot aff\social_profiles\tiktok_gia_dung" --disable-blink-features=AutomationControlled --start-maximized "https://www.tiktok.com/login"

echo.
echo ======================================================================
echo   TRÌNH DUYỆT ĐÃ ĐƯỢC MỞ TRÊN MÀN HÌNH!
echo   👉 Bạn hãy dùng app TikTok trên điện thoại để quét mã QR nhé.
echo ======================================================================
echo.
pause
