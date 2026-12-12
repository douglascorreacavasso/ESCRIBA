$ErrorActionPreference='Stop'
$base=Join-Path $env:RUNNER_TEMP 'ESCRIBA-coletor-teste'
$repo=Join-Path $base 'repo'
New-Item -ItemType Directory -Force -Path (Join-Path $repo 'PROGRAMA'),(Join-Path $repo 'TREINAMENTO') | Out-Null
Set-Content (Join-Path $repo 'PROGRAMA\main.py') '# teste'
$env:LOCALAPPDATA=Join-Path $base 'local'
$p=Join-Path $env:LOCALAPPDATA 'ESCRIBA\ACERVO_OFICIAL\_ESCRIBA_RETROATIVO'
$q=Join-Path $repo 'TREINAMENTO\ACERVO\PROCESSAR\_ESCRIBA_RETROATIVO'
New-Item -ItemType Directory -Force -Path $p,$q | Out-Null
Set-Content (Join-Path $p 'RELATORIO.json') '{"capturas":1006}'
Set-Content (Join-Path $q 'recorrencias.json') '[]'
Set-Content (Join-Path $p 'pipeline.lock.sqlite3') 'lock'
Set-Content (Join-Path $p 'ignorar.dll') 'dll'
Set-Content (Join-Path $p 'checkpoint.sqlite3') 'fixture'
$script=Join-Path $PSScriptRoot '..\empacotamento\coletar_resultados.ps1'
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -Repositorio $repo -NaoAbrir
if ($LASTEXITCODE -ne 0) {throw 'Falha coletor'}
$out=Join-Path $repo 'TREINAMENTO\RESULTADOS_INVESTIGACAO'
$m=Get-Content (Join-Path $out 'MANIFESTO_EXPORTACAO.json') -Raw | ConvertFrom-Json
if ($m.arquivos.Count -ne 3) {throw 'Quantidade incorreta'}
foreach ($row in $m.arquivos) {
    if ((Get-FileHash (Join-Path $out $row.partes[0])).Hash.ToLowerInvariant() -ne $row.sha256) {throw 'Hash incorreto'}
}
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -Repositorio $repo -NaoAbrir
if ($LASTEXITCODE -ne 0) {throw 'Falha segunda coleta'}
Write-Host 'Coleta de relatorios, banco, subpasta PROCESSAR, exclusao de DLL/lock e repeticao: OK'
