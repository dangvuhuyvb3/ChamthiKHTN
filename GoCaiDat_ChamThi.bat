@echo off
chcp 65001 >nul
setlocal
set "APP_DIR=%LOCALAPPDATA%\ChamThiApp"

echo ========================================================
echo   GO CAI DAT PHAN MEM CHAM THI TRAC NGHIEM
echo ========================================================
echo Luu y: Du lieu dot cham tai "%USERPROFILE%\ChamThi" SE DUOC GIU NGUYEN.
echo.
set /p "OK=Ban co chac muon go cai dat? (Y/N): "
if /i not "%OK%"=="Y" exit /b 0

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$desk = [Environment]::GetFolderPath('Desktop') + '\Cham thi trac nghiem.lnk'; " ^
  "if (Test-Path $desk) { Remove-Item -Force $desk }; " ^
  "$sm = [Environment]::GetFolderPath('Programs') + '\Cham thi trac nghiem'; " ^
  "if (Test-Path $sm) { Remove-Item -Recurse -Force $sm }"

if exist "%APP_DIR%" (
    start "" cmd /c "timeout /t 2 >nul & rmdir /s /q "%APP_DIR%""
)

echo Da go cai dat phan mem thanh cong!
pause
exit /b 0
