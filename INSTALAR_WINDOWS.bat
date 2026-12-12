@echo off
setlocal
set "ESCRIBA_SETUP=%TEMP%\ESCRIBA-Setup-Windows-x64-2.1.0.exe"
set "ESCRIBA_URL=https://github.com/douglascorreacavasso/ESCRIBA/releases/download/v2.1.0-windows/ESCRIBA-Setup-Windows-x64.exe"
set "ESCRIBA_HASH_URL=https://github.com/douglascorreacavasso/ESCRIBA/releases/download/v2.1.0-windows/SHA256.txt"
echo Baixando o instalador nativo ESCRIBA 2.1.0...
powershell.exe -NoLogo -NoProfile -Command "$ErrorActionPreference='Stop'; $ProgressPreference='Continue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri $env:ESCRIBA_URL -OutFile $env:ESCRIBA_SETUP; $hf=$env:ESCRIBA_SETUP+'.sha256'; Invoke-WebRequest -UseBasicParsing -Uri $env:ESCRIBA_HASH_URL -OutFile $hf; $expected=((Get-Content -Raw -LiteralPath $hf).Trim() -split '\s+')[0]; if((Get-FileHash -Algorithm SHA256 -LiteralPath $env:ESCRIBA_SETUP).Hash -ne $expected){throw 'SHA256 do instalador divergente'}"
if errorlevel 1 (
  echo Falha ao baixar ou verificar o instalador. Consulte a publicacao oficial:
  start "" "https://github.com/douglascorreacavasso/ESCRIBA/releases"
  pause
  exit /b 1
)
start "" /wait "%ESCRIBA_SETUP%"
if errorlevel 1 (
  echo A instalacao foi cancelada ou falhou. Nenhum dado do projeto foi excluido.
  pause
  exit /b 1
)
exit /b 0
