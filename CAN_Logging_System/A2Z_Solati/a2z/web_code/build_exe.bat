@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --clean --noconfirm CAN_Logging_System.spec
if errorlevel 1 pause
