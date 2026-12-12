@echo off
setlocal
cd /d "%~dp0PROGRAMA"
if exist "dist\ESCRIBA_Investigador\ESCRIBA_Investigador.exe" (
  "dist\ESCRIBA_Investigador\ESCRIBA_Investigador.exe" %*
  exit /b
)
if not exist ".venv\Scripts\python.exe" (
  echo Instale primeiro com INSTALAR_WINDOWS.bat na raiz do ESCRIBA.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" retroativo_main.py %*
if errorlevel 1 pause
