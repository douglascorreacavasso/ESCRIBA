@echo off
cd /d "%~dp0PROGRAMA"
py -3 -m venv .venv || exit /b 1
".venv\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1
echo Ambiente de desenvolvimento preparado. Abrindo aplicativo em modo fonte...
".venv\Scripts\python.exe" main.py
if errorlevel 1 pause
