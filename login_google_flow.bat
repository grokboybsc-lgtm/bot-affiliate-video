@echo off
chcp 65001 >nul
title Đăng Nhập Google Flow (Ảnh & Video)
cd /d "%~dp0"
echo ====================================================================
echo       ĐĂNG NHẬP GOOGLE FLOW ĐỂ TỰ ĐỘNG HÓA TẠO ẢNH & VIDEO
echo ====================================================================
echo.
echo 1. Cửa sổ Google Chrome sẽ được mở lên với hồ sơ riêng 'google_flow_profile'.
echo 2. Hãy đăng nhập tài khoản Google của bạn trên cửa sổ này.
echo 3. Sau khi vào được trang Google Flow, bạn có thể đóng cửa sổ lại.
echo    Hệ thống bot sẽ tự động ghi nhớ và chạy ngầm từ các lần sau!
echo.
echo ====================================================================
echo.
set CHROME_EXE=C:\Program Files\Google\Chrome\Application\chrome.exe
if not exist "%CHROME_EXE%" set CHROME_EXE=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe

"%CHROME_EXE%" --remote-debugging-port=9223 --user-data-dir="%~dp0google_flow_profile" --disable-blink-features=AutomationControlled --start-maximized "https://flow.google.com/"
pause
