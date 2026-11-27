@echo off
title Dang nhap Muse.ai
echo =========================================================
echo       DANG MO GOOGLE CHROME KET NOI TU DONG MUSE.AI
echo =========================================================
echo.
echo Cua so Chrome se duoc mo len san sang ket noi tu dong (cong 9222).
echo Ban chi can dang nhap tai khoan Muse.ai tren cua so Chrome nay.
echo.
echo Luu y: Sau khi dang nhap, ban co the de nguyen cua so Chrome nay
echo hoac tat di tuy thich, Bot deu tu dong ket noi va tao video duoc 100%!
echo =========================================================
echo.
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="D:\Projects\bot aff\muse_profile" --disable-blink-features=AutomationControlled --start-maximized "https://muse.ai/library/media?view=video"
