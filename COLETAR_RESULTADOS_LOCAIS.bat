@echo off
setlocal
cd /d "%~dp0"
echo ESCRIBA - recuperar resultados locais para o GitHub
echo Feche o ESCRIBA antes de executar. Revise os resultados antes de publicar.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0PROGRAMA\empacotamento\coletar_resultados.ps1" -Repositorio "%CD%" %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo Coleta terminou com codigo %RC%. Leia os avisos acima.
pause
exit /b %RC%
