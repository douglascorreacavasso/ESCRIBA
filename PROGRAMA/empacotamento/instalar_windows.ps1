param([switch]$Reparar)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$repo = 'douglascorreacavasso/ESCRIBA'
$headers = @{'User-Agent'='ESCRIBA-Windows-Installer'; 'Accept'='application/vnd.github+json'}
$reg = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{DD7F92D2-E375-482A-9B3D-085AC93AA2B7}_is1'
$installed = Get-ItemProperty -LiteralPath $reg -ErrorAction SilentlyContinue
$exe = $null
$localVersion = $null
if ($installed -and $installed.InstallLocation) {
    $exe = Join-Path $installed.InstallLocation 'ESCRIBA.exe'
    try { $localVersion = [version]$installed.DisplayVersion } catch {}
}
# Alguns instaladores antigos registram a versao, mas nao o InstallLocation.
if (!$exe -or !(Test-Path -LiteralPath $exe -PathType Leaf)) {
    $candidatos=@()
    if ($installed -and $installed.DisplayIcon) {
        $ico=($installed.DisplayIcon -replace ',\s*-?\d+
try {
    $releases = Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/releases?per_page=30" -Headers $headers
    $candidates = @($releases | Where-Object {
        -not $_.draft -and -not $_.prerelease -and $_.tag_name -match '^v[0-9]+\.[0-9]+\.[0-9]+-windows$' -and
        @($_.assets | Where-Object name -eq 'ESCRIBA-Setup-Windows-x64.exe').Count -eq 1
    } | Sort-Object -Property @{Expression={[version]($_.tag_name.Substring(1).Replace('-windows',''))};Descending=$true})
    if (!$candidates.Count) { throw 'Nenhuma release Windows estavel disponivel.' }
    $release = $candidates[0]
    $target = [version]($release.tag_name.Substring(1).Replace('-windows',''))
    Write-Host "Versao oficial disponivel: $target"
    if ($localVersion -and $localVersion -gt $target) {
        if ($exe -and (Test-Path -LiteralPath $exe)) { Start-Process -FilePath $exe; exit 0 }
        throw 'Versao instalada mais recente que a publica. Downgrade bloqueado.'
    }
    if (!$Reparar -and $localVersion -eq $target -and $exe -and (Test-Path -LiteralPath $exe)) {
        Write-Host 'ESCRIBA ja atualizado. Abrindo programa sem baixar ou reinstalar.'
        Start-Process -FilePath $exe
        exit 0
    }
    $asset = @($release.assets | Where-Object name -eq 'ESCRIBA-Setup-Windows-x64.exe')[0]
    $checksum = @($release.assets | Where-Object name -eq 'SHA256.txt')[0]
    $prefix = "https://github.com/$repo/releases/download/$($release.tag_name)/"
    if (!$asset.browser_download_url.StartsWith($prefix)) {throw 'URL do instalador invalida'}
    $cache = Join-Path $env:LOCALAPPDATA 'ESCRIBA\cache-instalacao'
    New-Item -ItemType Directory -Path $cache -Force | Out-Null
    $setup = Join-Path $cache "ESCRIBA-Setup-$target.exe"
    if ($asset.digest -match '^sha256:([0-9a-f]{64})$') {$expected=$Matches[1]}
    else {
        if (!$checksum -or !$checksum.browser_download_url.StartsWith($prefix)) {throw 'SHA256 oficial indisponivel'}
        $hf=Join-Path $cache "SHA256-$target.txt"
        Invoke-WebRequest -UseBasicParsing -Uri $checksum.browser_download_url -OutFile $hf
        $expected=((Get-Content -Raw -LiteralPath $hf).Trim() -split '\s+')[0]
    }
    if ($expected -notmatch '^[0-9a-fA-F]{64}$') {throw 'SHA256 invalido'}
    if (!(Test-Path -LiteralPath $setup) -or (Get-FileHash -Algorithm SHA256 -LiteralPath $setup).Hash -ne $expected) {
        $part=$setup+'.part'
        Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $part
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $part).Hash -ne $expected) {Remove-Item -LiteralPath $part -Force;throw 'SHA256 do instalador divergente'}
        Move-Item -LiteralPath $part -Destination $setup -Force
    } else { Write-Host 'Instalador verificado no cache. Sem novo download.' }
    if ($localVersion) { Write-Host 'O instalador vai atualizar ou reparar a mesma pasta.' }
    if ($exe -and (Test-Path -LiteralPath $exe)) {
        $dir=Split-Path -Parent $exe
        Write-Host "Atualizacao no local existente: $dir"
        if (Get-Process -Name ESCRIBA -ErrorAction SilentlyContinue) {
            Write-Host 'Feche o ESCRIBA para atualizar os arquivos em uso; nenhuma pesquisa sera apagada.'
            exit 1
        }
        # Atualizacao direta sem escolher pasta nem repetir assistente de instalacao.
        $p=Start-Process -FilePath $setup -ArgumentList @('/SILENT','/SUPPRESSMSGBOXES','/NORESTART','/LANG=brazilianportuguese',('/DIR="'+$dir+'"')) -Wait -PassThru
    } else {
        $p=Start-Process -FilePath $setup -Wait -PassThru
    }
    if ($p.ExitCode -ne 0) { throw "Instalacao cancelada ou falhou (codigo $($p.ExitCode))." }
    if ($exe) {
        $manifest=Join-Path (Split-Path -Parent $exe) 'versao.json'
        if (!(Test-Path -LiteralPath $manifest) -or [version]((Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json).versao) -ne $target) {throw 'Versao instalada nao corresponde a atualizacao esperada.'}
        Write-Host "Atualizacao concluida: $target"
        Start-Process -FilePath $exe
    }
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host "Publicacoes oficiais: https://github.com/$repo/releases"
    if (!$Reparar -and $exe -and (Test-Path -LiteralPath $exe)) { Write-Host 'A versao atual permanece disponivel no atalho ESCRIBA.' }
    exit 1
}
,'').Trim('"')
        if ([IO.Path]::GetFileName($ico) -eq 'ESCRIBA.exe') {$candidatos+=$ico}
    }
    $candidatos+=(Join-Path $env:LOCALAPPDATA 'Programs\ESCRIBA\ESCRIBA.exe')
    $exe=$null
    foreach ($f in $candidatos) {
        if (Test-Path -LiteralPath $f -PathType Leaf) {$exe=(Resolve-Path -LiteralPath $f).Path;break}
    }
}
if ($exe -and (Test-Path -LiteralPath $exe)) {
    $manifest=Join-Path (Split-Path -Parent $exe) 'versao.json'
    if (Test-Path -LiteralPath $manifest) {
        try {$localVersion=[version]((Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json).versao)} catch {}
    }
    Write-Host "Aplicativo localizado: $exe"
} else {$exe=$null;$localVersion=$null}
if ($localVersion) { Write-Host "Versao instalada: $localVersion" }
try {
    $releases = Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/releases?per_page=30" -Headers $headers
    $candidates = @($releases | Where-Object {
        -not $_.draft -and -not $_.prerelease -and $_.tag_name -match '^v[0-9]+\.[0-9]+\.[0-9]+-windows$' -and
        @($_.assets | Where-Object name -eq 'ESCRIBA-Setup-Windows-x64.exe').Count -eq 1
    } | Sort-Object -Property @{Expression={[version]($_.tag_name.Substring(1).Replace('-windows',''))};Descending=$true})
    if (!$candidates.Count) { throw 'Nenhuma release Windows estavel disponivel.' }
    $release = $candidates[0]
    $target = [version]($release.tag_name.Substring(1).Replace('-windows',''))
    Write-Host "Versao oficial disponivel: $target"
    if ($localVersion -and $localVersion -gt $target) {
        if ($exe -and (Test-Path -LiteralPath $exe)) { Start-Process -FilePath $exe; exit 0 }
        throw 'Versao instalada mais recente que a publica. Downgrade bloqueado.'
    }
    if (!$Reparar -and $localVersion -eq $target -and $exe -and (Test-Path -LiteralPath $exe)) {
        Write-Host 'ESCRIBA ja atualizado. Abrindo programa sem baixar ou reinstalar.'
        Start-Process -FilePath $exe
        exit 0
    }
    $asset = @($release.assets | Where-Object name -eq 'ESCRIBA-Setup-Windows-x64.exe')[0]
    $checksum = @($release.assets | Where-Object name -eq 'SHA256.txt')[0]
    $prefix = "https://github.com/$repo/releases/download/$($release.tag_name)/"
    if (!$asset.browser_download_url.StartsWith($prefix)) {throw 'URL do instalador invalida'}
    $cache = Join-Path $env:LOCALAPPDATA 'ESCRIBA\cache-instalacao'
    New-Item -ItemType Directory -Path $cache -Force | Out-Null
    $setup = Join-Path $cache "ESCRIBA-Setup-$target.exe"
    if ($asset.digest -match '^sha256:([0-9a-f]{64})$') {$expected=$Matches[1]}
    else {
        if (!$checksum -or !$checksum.browser_download_url.StartsWith($prefix)) {throw 'SHA256 oficial indisponivel'}
        $hf=Join-Path $cache "SHA256-$target.txt"
        Invoke-WebRequest -UseBasicParsing -Uri $checksum.browser_download_url -OutFile $hf
        $expected=((Get-Content -Raw -LiteralPath $hf).Trim() -split '\s+')[0]
    }
    if ($expected -notmatch '^[0-9a-fA-F]{64}$') {throw 'SHA256 invalido'}
    if (!(Test-Path -LiteralPath $setup) -or (Get-FileHash -Algorithm SHA256 -LiteralPath $setup).Hash -ne $expected) {
        $part=$setup+'.part'
        Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $part
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $part).Hash -ne $expected) {Remove-Item -LiteralPath $part -Force;throw 'SHA256 do instalador divergente'}
        Move-Item -LiteralPath $part -Destination $setup -Force
    } else { Write-Host 'Instalador verificado no cache. Sem novo download.' }
    if ($localVersion) { Write-Host 'O instalador vai atualizar ou reparar a mesma pasta.' }
    $p=Start-Process -FilePath $setup -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "Instalacao cancelada ou falhou (codigo $($p.ExitCode))." }
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host "Publicacoes oficiais: https://github.com/$repo/releases"
    if (!$Reparar -and $exe -and (Test-Path -LiteralPath $exe)) { Write-Host 'A versao atual permanece disponivel no atalho ESCRIBA.' }
    exit 1
}
