@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "APP_DIR=%LOCALAPPDATA%\ChamThiApp"

echo ========================================================
echo   CAI DAT PHAN MEM CHAM THI TRAC NGHIEM (1 CHAM)
echo ========================================================
echo Thu muc cai dat: "%APP_DIR%"
echo Du lieu dot cham: "%USERPROFILE%\ChamThi"
echo.

REM 1. Tim Python 3.10+
set "PY_CMD="
py -3 -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>&1 && set "PY_CMD=py -3"
if not defined PY_CMD (
    python -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>&1 && set "PY_CMD=python"
)

if not defined PY_CMD (
    echo [!] May chua co Python 3.10+. Dang tu dong cai Python 3.12 qua winget...
    winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        set "PY_CMD="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""
    ) else (
        py -3 -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>&1 && set "PY_CMD=py -3"
    )
)

if not defined PY_CMD (
    echo.
    echo [LOI] Khong tim thay hoac khong cai duoc Python 3.10+.
    echo       Hay tai Python 3.12 tai https://www.python.org/downloads/
    echo       (nho tick o "Add python.exe to PATH") roi chay lai file nay.
    pause
    exit /b 1
)

echo [1/5] Dang sao chep ma nguon vao "%APP_DIR%"...
if not exist "%APP_DIR%" mkdir "%APP_DIR%"
copy /y "%~dp0main.py" "%APP_DIR%\" >nul || goto loi
copy /y "%~dp0requirements.txt" "%APP_DIR%\" >nul || goto loi
if exist "%~dp0LICENSE" copy /y "%~dp0LICENSE" "%APP_DIR%\" >nul
if exist "%~dp0GoCaiDat_ChamThi.bat" copy /y "%~dp0GoCaiDat_ChamThi.bat" "%APP_DIR%\" >nul
robocopy "%~dp0chamthi" "%APP_DIR%\chamthi" /E /NFL /NDL /NJH /NJS /NC /NS >nul
if errorlevel 8 goto loi
robocopy "%~dp0omrkit" "%APP_DIR%\omrkit" /E /NFL /NDL /NJH /NJS /NC /NS >nul
if errorlevel 8 goto loi

echo [2/5] Dang tao moi truong Python rieng (.venv)...
if not exist "%APP_DIR%\.venv\Scripts\python.exe" (
    call %PY_CMD% -m venv "%APP_DIR%\.venv" || goto loi
)

echo [3/5] Dang cai dat cac thu vien (lan dau mat 1-2 phut)...
"%APP_DIR%\.venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
"%APP_DIR%\.venv\Scripts\python.exe" -m pip install -r "%APP_DIR%\requirements.txt" || goto loi

echo [4/5] Dang kiem tra hoat dong phan mem (selftest)...
"%APP_DIR%\.venv\Scripts\python.exe" "%APP_DIR%\main.py" --selftest || goto loi

echo [5/5] Dang tao bieu tuong tren Desktop va Start Menu...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$app = $env:LOCALAPPDATA + '\ChamThiApp'; " ^
  "$pyw = $app + '\.venv\Scripts\pythonw.exe'; " ^
  "$main = '"' + $app + '\main.py"'; " ^
  "$desk = [Environment]::GetFolderPath('Desktop'); " ^
  "$s1 = $ws.CreateShortcut($desk + '\Cham thi trac nghiem.lnk'); " ^
  "$s1.TargetPath = $pyw; $s1.Arguments = $main; $s1.WorkingDirectory = $app; $s1.Description = 'Phan mem cham thi trac nghiem'; $s1.Save(); " ^
  "$sm = [Environment]::GetFolderPath('Programs') + '\Cham thi trac nghiem'; " ^
  "New-Item -ItemType Directory -Force -Path $sm | Out-Null; " ^
  "$s2 = $ws.CreateShortcut($sm + '\Cham thi trac nghiem.lnk'); " ^
  "$s2.TargetPath = $pyw; $s2.Arguments = $main; $s2.WorkingDirectory = $app; $s2.Save(); " ^
  "$s3 = $ws.CreateShortcut($sm + '\Go cai dat Cham thi.lnk'); " ^
  "$s3.TargetPath = $app + '\GoCaiDat_ChamThi.bat'; $s3.WorkingDirectory = $app; $s3.Save()"
if errorlevel 1 goto loi

echo.
echo ========================================================
echo   CAI DAT THANH CONG!
echo   Mo phan mem tu bieu tuong "Cham thi trac nghiem" ngoai Desktop.
echo ========================================================
start "" "%APP_DIR%\.venv\Scripts\pythonw.exe" "%APP_DIR%\main.py"
pause
exit /b 0

:loi
echo.
echo [LOI] Qua trinh cai dat gap su co. Hay kiem tra ket noi mang va chup man hinh nay gui lai.
pause
exit /b 1
