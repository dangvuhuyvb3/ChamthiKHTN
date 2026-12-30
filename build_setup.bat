@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ========================================================
echo   DONG GOI PHAN MEM CHAM THI & TAO FILE SETUP (.EXE)
echo ========================================================
echo.

call "%~dp0build_exe.bat" --no-pause
if errorlevel 1 goto loi

set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    for /f "delims=" %%I in ('where iscc 2^>nul') do if not defined ISCC set "ISCC=%%I"
)

if not defined ISCC (
    echo [!] Chua tim thay Inno Setup 6. Dang thu cai qua winget...
    winget install -e --id JRSoftware.InnoSetup --accept-package-agreements --accept-source-agreements
    if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
    if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
)

if not defined ISCC (
    echo.
    echo [!] Khong tim thay Inno Setup 6 de tao file ChamThi-Setup.exe.
    echo     - Ban di dong da tao xong tai: dist\ChamThi\ChamThi.exe
    echo     - De tao ChamThi-Setup.exe, tai Inno Setup 6 tai https://jrsoftware.org/isinfo.php
    echo       roi chay lai file build_setup.bat nay (hoac chay GitHub Actions exe.yml).
    pause
    exit /b 0
)

echo.
echo [+] Dang bien dich file cai dat ChamThi-Setup.exe...
"%ISCC%" "installer\ChamThi.iss"
if errorlevel 1 goto loi

echo.
echo ========================================================
echo   HOAN TAT!
echo   1. File cai dat cho moi PC : dist\ChamThi-Setup.exe
echo   2. Ban di dong (chep USB)  : dist\ChamThi\ChamThi.exe
echo ========================================================
pause
exit /b 0

:loi
echo.
echo [LOI] Qua trinh dong goi bi loi. Hay chup man hinh nay gui lai.
pause
exit /b 1
