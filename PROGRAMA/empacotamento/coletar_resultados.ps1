param([string]$Repositorio=(Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),[string]$OrigemExtra='',[switch]$NaoAbrir)
$ErrorActionPreference='Stop'
$repo=(Resolve-Path -LiteralPath $Repositorio).Path
if (!(Test-Path -LiteralPath (Join-Path $repo 'PROGRAMA\main.py')) -or !(Test-Path -LiteralPath (Join-Path $repo 'TREINAMENTO'))) {throw 'Execute na raiz do clone ESCRIBA.'}
$aberto=[bool](Get-Process -Name ESCRIBA,ESCRIBA_Investigador -ErrorAction SilentlyContinue)
if ($aberto) {
    Write-Host 'ESCRIBA aberto. Somente relatorios finalizados serao verificados; bancos ficam intactos.' -ForegroundColor Yellow
    $config=Join-Path $env:LOCALAPPDATA 'ESCRIBA\CONFIGURACAO\preferencias.json'
    $base=Join-Path $repo 'TREINAMENTO\ACERVO'
    if (Test-Path -LiteralPath $config) {
        try {$pref=Get-Content -Raw -LiteralPath $config | ConvertFrom-Json; if ($pref.acervo) {$base=$pref.acervo}} catch {}
    }
    if ($OrigemExtra) {$base=$OrigemExtra}
    $out=Join-Path $base '_ESCRIBA_RETROATIVO'
    $rel=Join-Path $out 'RELATORIO.json'
    if (!(Test-Path -LiteralPath $rel)) {Write-Host 'Nenhum relatorio final disponivel. Conclua a pesquisa ou feche o programa para coleta completa.';exit 2}
    $hash=(Get-FileHash -LiteralPath $rel -Algorithm SHA256).Hash
    $pastas=Join-Path $repo 'TREINAMENTO\RESULTADOS_INVESTIGACAO'
    $encontrado=$null
    if (Test-Path -LiteralPath $pastas) {
        foreach ($p in (Get-ChildItem -LiteralPath $pastas -Directory -Filter 'RELATORIOS_*')) {
            $f=Join-Path $p.FullName 'RELATORIO.json'
            if ((Test-Path -LiteralPath $f) -and (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash -eq $hash -and (Test-Path -LiteralPath (Join-Path $p.FullName 'MANIFESTO_EXPORTACAO.json'))) {$encontrado=$p.FullName;break}
        }
    }
    if ($encontrado) {
        Write-Host "Relatorio final ja exportado: $encontrado" -ForegroundColor Green
        Write-Host 'Pode revisar e compartilhar os relatorios. Para copiar bancos e checkpoints, feche o ESCRIBA e execute novamente.'
        if (!$NaoAbrir) {Start-Process explorer.exe -ArgumentList ('"'+$encontrado+'"')}
        exit 0
    }
    Write-Host 'Use Exportar resultados na tela quando a pesquisa terminar, ou feche o programa para coleta completa.' -ForegroundColor Yellow
    exit 2
}
$dest=Join-Path $repo 'TREINAMENTO\RESULTADOS_INVESTIGACAO'
$roots=@(
    @{id='ACERVO_OFICIAL';path=(Join-Path $env:LOCALAPPDATA 'ESCRIBA\ACERVO_OFICIAL')},
    @{id='ACERVO_LOCAL';path=(Join-Path $env:LOCALAPPDATA 'ESCRIBA\ACERVO')},
    @{id='ACERVO_REPOSITORIO';path=(Join-Path $repo 'TREINAMENTO\ACERVO')},
    @{id='DADOS_WINDOWS';path=(Join-Path $env:LOCALAPPDATA 'ESCRIBA\DADOS')},
    @{id='DADOS_REPOSITORIO';path=(Join-Path $repo 'PROGRAMA\DADOS')},
    @{id='ACERVO_INSTALACAO_ANTIGA';path=(Join-Path $env:LOCALAPPDATA 'Programs\ESCRIBA\_internal\TREINAMENTO\ACERVO')},
    @{id='DADOS_INSTALACAO_ANTIGA';path=(Join-Path $env:LOCALAPPDATA 'Programs\ESCRIBA\_internal\DADOS')}
)
if ($env:ESCRIBA_ACERVO) {$roots+=@{id='ACERVO_CONFIGURADO';path=$env:ESCRIBA_ACERVO}}
if ($env:ESCRIBA_DADOS) {$roots+=@{id='DADOS_CONFIGURADOS';path=$env:ESCRIBA_DADOS}}
if ($OrigemExtra) {$roots+=@{id='ORIGEM_EXTRA';path=$OrigemExtra}}
$seen=@{}
$records=New-Object 'System.Collections.Generic.List[object]'
$warnings=New-Object 'System.Collections.Generic.List[string]'
$researchExt=@('.json','.jsonl','.csv','.tsv','.txt','.md','.sqlite','.sqlite3','.db','.npz','.npy','.png','.jpg','.jpeg','.webp','.bin','.svg','.zip')
function Copy-Research($file,$rel,$label) {
    if ($file.Name -match '\.lock\.sqlite3$|\.tmp$|\.sqlite3-shm$|\.sqlite3-wal$') {return}
    if ($file.Extension.ToLowerInvariant() -notin $researchExt) {return}
    if ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) {return}
    # Databases with pending WAL require a clean shutdown/checkpoint; never silently export stale data.
    if ($file.Extension -in @('.sqlite','.sqlite3','.db')) {
        $wal=$file.FullName+'-wal'
        if ((Test-Path -LiteralPath $wal) -and (Get-Item -LiteralPath $wal).Length -gt 0) {
            $warnings.Add("Banco com WAL pendente, preservado na origem: $label/$rel");return
        }
    }
    $hash=(Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash.ToLowerInvariant()
    $target=Join-Path (Join-Path $dest $label) $rel
    $parts=@()
    if ($file.Length -le 90000000) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
        if (!(Test-Path -LiteralPath $target) -or (Get-FileHash -Algorithm SHA256 -LiteralPath $target).Hash.ToLowerInvariant() -ne $hash) {
            Copy-Item -LiteralPath $file.FullName -Destination ($target+'.tmp') -Force
            if ((Get-FileHash -Algorithm SHA256 -LiteralPath ($target+'.tmp')).Hash.ToLowerInvariant() -ne $hash) {throw "Origem mudou durante copia: $rel"}
            Move-Item -LiteralPath ($target+'.tmp') -Destination $target -Force
        }
        $parts=@("$label/$($rel.Replace('\','/'))")
    } else {
        $partdir=$target+'.partes-'+$hash.Substring(0,12)
        New-Item -ItemType Directory -Path $partdir -Force | Out-Null
        $stream=[IO.File]::OpenRead($file.FullName);$buffer=New-Object byte[] (4*1024*1024);$n=0
        try {
            while ($stream.Position -lt $stream.Length) {
                $n++;$name=('parte-{0:D4}.bin' -f $n);$p=Join-Path $partdir $name
                $out=[IO.File]::Create($p+'.tmp')
                try {
                    $remaining=[Math]::Min(64MB,$stream.Length-$stream.Position)
                    while ($remaining -gt 0) {
                        $read=$stream.Read($buffer,0,[int][Math]::Min($remaining,$buffer.Length))
                        if ($read -le 0) {throw 'Leitura incompleta'}
                        $out.Write($buffer,0,$read);$remaining-=$read
                    }
                } finally {$out.Dispose()}
                Move-Item -LiteralPath ($p+'.tmp') -Destination $p -Force
                $parts+=("$label/$($rel.Replace('\','/')).partes-"+$hash.Substring(0,12)+"/$name")
            }
        } finally {$stream.Dispose()}
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash.ToLowerInvariant() -ne $hash) {throw "Origem mudou durante copia: $rel"}
    }
    $records.Add([ordered]@{origem=$label;arquivo=$rel.Replace('\','/');bytes=$file.Length;sha256=$hash;partes=$parts})
}
function Get-ResearchFiles($folder) {
    if ($folder.Attributes -band [IO.FileAttributes]::ReparsePoint) {return}
    foreach ($f in (Get-ChildItem -LiteralPath $folder.FullName -Force)) {
        if ($f.Attributes -band [IO.FileAttributes]::ReparsePoint) {continue}
        if ($f.PSIsContainer) {
            if ($f.Name -notin @('.git','.venv','__pycache__','build','dist','_internal','cache-instalacao','logs')) {Get-ResearchFiles $f}
        } else {$f}
    }
}
foreach ($root in $roots) {
    if (!$root.path -or !(Test-Path -LiteralPath $root.path -PathType Container)) {continue}
    $base=(Resolve-Path -LiteralPath $root.path).Path.TrimEnd('\')
    if ($seen.ContainsKey($base)) {continue}
    $seen[$base]=$true
    Write-Host "Buscando $($root.id)..."
    $isData=$root.id.StartsWith('DADOS')
    # Acervos: somente resultados, revisoes e checkpoints. Nao recopie o manuscrito.
    # DADOS: pesquisa da aplicacao, nao bibliotecas/credenciais do sistema.
    $targets=@()
    if ($isData -or (Split-Path -Leaf $base) -eq '_ESCRIBA_RETROATIVO') {$targets+=Get-Item -LiteralPath $base}
    else {
        foreach ($sub in @('_ESCRIBA_RETROATIVO','PROCESSAR\_ESCRIBA_RETROATIVO','RESERVA\_ESCRIBA_RETROATIVO')) {
            $p=Join-Path $base $sub
            if (Test-Path -LiteralPath $p -PathType Container) {$targets+=Get-Item -LiteralPath $p}
        }
        foreach ($nome in @('REVISOES_FACES.json','ANCORAS_SEMANTICAS.json','TRANSCRICAO_REVISADA.json','REVISOES_DESENHO.json')) {
            $p=Join-Path $base $nome
            if (Test-Path -LiteralPath $p -PathType Leaf) {$targets+=Get-Item -LiteralPath $p}
        }
    }
    foreach ($t in $targets) {
        $files=if ($t.PSIsContainer) {Get-ResearchFiles $t} else {@($t)}
        foreach ($f in $files) {
            $rel=$f.FullName.Substring($base.Length).TrimStart('\')
            if ($rel -match '(^|\\)(\.git|\.venv|__pycache__|build|dist|_internal|cache-instalacao|logs)(\\|$)' -or $f.Name -match '(?i)credential|secret|token|password|^\.env') {continue}
            try {Copy-Research $f $rel $root.id} catch {$warnings.Add("$($root.id)/$rel : $($_.Exception.Message)")}
        }
    }
}
if (!$records.Count) {Write-Host 'Nenhum resultado encontrado. Verifique a pasta escolhida na tela de analise.' -ForegroundColor Yellow;exit 2}
New-Item -ItemType Directory -Path $dest -Force | Out-Null
$manifest=[ordered]@{versao=1;arquivos=$records.ToArray();avisos=$warnings.ToArray();nota='Resultados locais coletados; candidatos nao equivalem a traducoes confirmadas. Partes numeradas devem ser concatenadas na ordem e verificadas pelo SHA256. Revise antes de publicar no repositorio publico.'}
$manifest | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $dest 'MANIFESTO_EXPORTACAO.json') -Encoding UTF8
Write-Host "Copiados/verificados: $($records.Count). Avisos: $($warnings.Count)." -ForegroundColor Green
Write-Host "Destino: $dest"
Write-Host 'Revise os arquivos e use Commit + Push no GitHub Desktop. Nenhum push automatico foi realizado.'
if ($warnings.Count) {$warnings | ForEach-Object {Write-Host $_ -ForegroundColor Yellow}}
if (!$NaoAbrir) {Start-Process explorer.exe -ArgumentList ('"'+$dest+'"')}
if ($warnings.Count) {exit 3}
exit 0
