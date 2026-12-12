@echo off
setlocal
set "EXE=%LOCALAPPDATA%\Programs\ESCRIBA\ESCRIBA.exe"
if not exist "%EXE%" (
  for /f "usebackq delims=" %%I in (`powershell.exe -NoProfile -Command "$p=Get-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{DD7F92D2-E375-482A-9B3D-085AC93AA2B7}_is1' -ErrorAction SilentlyContinue; if($p.InstallLocation){Join-Path $p.InstallLocation 'ESCRIBA.exe'}"`) do set "EXE=%%I"
)
if exist "%EXE%" (
  start "" "%EXE%" %*
  exit /b 0
)
echo ESCRIBA instalado nao foi localizado. Executando o instalador oficial.
call "%~dp0INSTALAR_WINDOWS.bat"
exit /b %errorlevel%
