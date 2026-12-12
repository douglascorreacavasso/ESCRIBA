@echo off
setlocal
cd /d "%~dp0PROGRAMA"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" retroativo_main.py %*
  exit /b
)
if exist "dist\ESCRIBA_Investigador\ESCRIBA_Investigador.exe" (
  "dist\ESCRIBA_Investigador\ESCRIBA_Investigador.exe" %*
  exit /b
)
echo Execute INSTALAR_WINDOWS.bat ou instale o investigador compilado.
pause
exit /b 1
