@echo off
setlocal
set "EXE=%LOCALAPPDATA%\Programs\ESCRIBA\ESCRIBA.exe"
if exist "%EXE%" (
  start "" "%EXE%"
  exit /b 0
)
echo ESCRIBA instalado nao foi localizado. Executando o instalador oficial.
call "%~dp0INSTALAR_WINDOWS.bat"
exit /b %errorlevel%
