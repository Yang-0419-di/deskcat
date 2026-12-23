@echo off
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1

set "PY=python"
where py >nul 2>nul
if not errorlevel 1 set "PY=py"

%PY% publish.py
echo.
pause
