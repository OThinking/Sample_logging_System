@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python was not found.
    echo Install 64-bit Python 3.10 or newer from https://www.python.org/downloads/windows/
    echo Enable "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating a local Python environment...
    python -m venv .venv
    if errorlevel 1 goto :failed
)

echo [2/3] Installing/updating required packages...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :failed

echo [3/3] Starting CAN Logging System...
".venv\Scripts\python.exe" server.py
if errorlevel 1 goto :failed
exit /b 0

:failed
echo.
echo [ERROR] Setup or startup failed. Send the error shown above to the administrator.
pause
exit /b 1
