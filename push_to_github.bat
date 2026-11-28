@echo off
chcp 65001 >nul
cd /d "D:\Projects\bot aff"
echo ========================================================
echo   Đang đẩy mã nguồn bot lên GitHub của bạn...
echo ========================================================
git branch -M main
git push -u origin main
echo.
echo Hoàn tất! Bấm phím bất kỳ để đóng cửa sổ này.
pause >nul
