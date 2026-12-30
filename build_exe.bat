@echo off
cd /d "%~dp0"

set "PY=python"
where py >nul 2>nul
if not errorlevel 1 set "PY=py"

call :ensure_pip
if errorlevel 1 goto fail
echo Installing build tools...
%PY% -m pip install -r requirements.txt pyinstaller
%PY% -m pip install --upgrade certifi
if errorlevel 1 goto fail

echo Closing DeskCat.exe if it is running...
taskkill /f /im DeskCat.exe >nul 2>nul
timeout /t 1 /nobreak >nul
if exist "dist\DeskCat.exe" del /f /q "dist\DeskCat.exe" >nul 2>nul
if exist "dist\DeskCat.exe" goto locked

echo Building DeskCat.exe ...
%PY% -m PyInstaller --noconfirm --noconsole --onefile --hidden-import certifi --name DeskCat main.py
if errorlevel 1 goto fail

echo.
echo Done! Your program is at: dist\DeskCat.exe
pause
exit /b 0

:fail
echo.
echo Build failed, see the messages above.
pause
exit /b 1

:locked
chcp 65001 >nul
echo.
echo ============================================================
echo  舊的 dist\DeskCat.exe 被鎖住，沒辦法覆蓋。
echo  請確認：
echo   1. 桌面上的貓已經關掉（右下角圖示 → 結束）
echo   2. 沒有用檔案總管或防毒軟體開著這個檔案
echo  然後再執行一次這個檔案。
echo ============================================================
pause
exit /b 1

:ensure_pip
%PY% -c "import sys, encodings" >nul 2>nul
if errorlevel 1 goto broken
%PY% -m pip --version >nul 2>nul
if not errorlevel 1 exit /b 0
echo pip not found, trying to install it...
%PY% -m ensurepip --upgrade
%PY% -m pip --version >nul 2>nul
if not errorlevel 1 exit /b 0
:broken
chcp 65001 >nul
echo.
echo ============================================================
echo  你電腦上的 Python 安裝不完整（缺少標準函式庫或 pip）。
echo  修復方式：
echo   1. 到 https://www.python.org/downloads/ 下載最新版 Python
echo   2. 安裝時勾選「Add python.exe to PATH」
echo      並確認「pip」和「py launcher」有勾選（預設就有）
echo   3. 裝完後重新開啟這個檔案
echo  若問題仍在，請在命令提示字元輸入 set PYTHONHOME
echo  如果有顯示值，請到「環境變數」把 PYTHONHOME 刪除。
echo ============================================================
exit /b 1
