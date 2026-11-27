@echo off
title Giai phong Chrome khoa ho so
echo =========================================================
echo       DANG DONG CAC TIEN TRINH CHROME CHAY NGAM
echo =========================================================
echo.
echo Dang tat cac tien trinh Chrome dang giu khoa thu muc...
taskkill /F /IM chrome.exe /T >nul 2>&1

echo.
echo Dang xoa cac file lock tam thoi neu con sot lai...
del /F /Q "muse_profile\lockfile" >nul 2>&1
del /F /Q "muse_profile\SingletonLock" >nul 2>&1
del /F /Q "muse_profile\SingletonCookie" >nul 2>&1
del /F /Q "muse_profile\SingletonSocket" >nul 2>&1

for /d %%D in ("social_profiles\*") do (
    del /F /Q "%%D\lockfile" >nul 2>&1
    del /F /Q "%%D\SingletonLock" >nul 2>&1
    del /F /Q "%%D\SingletonCookie" >nul 2>&1
    del /F /Q "%%D\SingletonSocket" >nul 2>&1
)

echo.
echo =========================================================
echo   DA GIAI PHONG XONG! 
echo   Bay gio ban co the quay lai Web Studio bam "Dang Video"!
echo =========================================================
echo.
pause
