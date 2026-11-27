@echo off
title Dang nhap Hedra.com de tu dong tao video Lip-Sync
echo ======================================================================
echo       DANG MO GOOGLE CHROME DE DANG NHAP HEDRA.COM (STUDIO VIDEO)
echo ======================================================================
echo.
echo Cua so Chrome se duoc mo len voi trang studio Hedra.com (cong 9223).
echo Ban chi can dang nhap tai khoan Google/Hedra tren cua so nay.
echo.
echo Meo: Neu tai khoan hien tai het credits, ban co the dang xuat va
echo dang nhap bang 1 tai khoan Gmail moi de nhan credits mien phi!
echo.
echo ======================================================================
echo.
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9223 --user-data-dir="D:\Projects\bot aff\hedra_profile" --disable-blink-features=AutomationControlled --start-maximized "https://www.hedra.com/app/video"
