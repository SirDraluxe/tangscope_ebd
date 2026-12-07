@echo off
setlocal
cd /d "%~dp0"
py -3.12 -m venv .venv || exit /b 1
.venv\Scripts\python -m pip install -r requirements.txt pyinstaller || exit /b 1
.venv\Scripts\python -m PyInstaller --noconfirm --onefile --windowed --name TangScope --add-data "workbench.ui;." --hidden-import serial.tools.list_ports_windows app.py || exit /b 1
echo dist\TangScope.exe
