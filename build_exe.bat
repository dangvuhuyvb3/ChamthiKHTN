@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -m venv .venv || goto loi
.venv\Scripts\python -m pip install -r requirements.txt "pyinstaller>=6.0" || goto loi
.venv\Scripts\python -m PyInstaller --noconfirm --onedir --windowed --name ChamThi --collect-all pypdfium2 --collect-all pypdfium2_raw --collect-all docx --collect-all reportlab main.py || goto loi
start /wait "" "dist\ChamThi\ChamThi.exe" --selftest
if errorlevel 1 goto loi
echo XONG: copy ca thu muc dist\ChamThi sang may khac va chay ChamThi.exe
if /i not "%~1"=="--no-pause" pause
exit /b 0
:loi
echo LOI: chup man hinh nay gui lai
if /i not "%~1"=="--no-pause" pause
exit /b 1
