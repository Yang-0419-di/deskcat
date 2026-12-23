@echo off
cd /d "%~dp0"

set "PY=python"
set "PYW=pythonw"
where py >nul 2>nul
if errorlevel 1 goto check
set "PY=py"
set "PYW=pyw"

:check
%PY% -c "import PySide6" >nul 2>nul
if not errorlevel 1 goto launch

call :ensure_pip
if errorlevel 1 goto fail
echo First run: installing PySide6, please wait...
%PY% -m pip install -r requirements.txt
if errorlevel 1 goto fail

:launch
start "" %PYW% main.py
exit /b 0

:fail
echo.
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
