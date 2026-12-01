@echo off
title AI Video Affiliate Studio
echo =========================================================
echo    DANG KHOI DONG AI VIDEO AFFILIATE STUDIO (1080x1920)
echo =========================================================
echo Trinh duyet se tu dong mo tai: http://localhost:8505
echo Nhan Ctrl + C trong cua so nay neu muon tat Studio.
echo.
python -m streamlit run app.py --server.port 8505 --server.headless true
pause
