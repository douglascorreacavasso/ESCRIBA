@echo off
setlocal
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0PROGRAMA\empacotamento\instalar_windows.ps1" %*
if errorlevel 1 (pause & exit /b 1)
exit /b 0
