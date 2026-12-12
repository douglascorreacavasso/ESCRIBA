@echo off
setlocal
cd /d "%~dp0"
echo ESCRIBA - recuperar resultados locais para o GitHub
echo Com o ESCRIBA aberto: verifica a exportacao de relatorios. Fechado: coleta bancos e checkpoints.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0PROGRAMA\empacotamento\coletar_resultados.ps1" -Repositorio "%CD%" %*
set "RC=%ERRORLEVEL%"
if "%RC%"=="2" echo Nenhum relatorio final verificavel. Use a exportacao na tela ou feche o programa.
if "%RC%"=="3" echo Coleta parcial. Leia os avisos acima.
if "%RC%"=="1" echo Falha na coleta. Leia os avisos acima.
pause
exit /b %RC%
