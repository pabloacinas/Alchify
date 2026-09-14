param(
    [string]$ApkPath,
    [string]$Version,
    [string]$BuildNumber
)

$ErrorActionPreference = 'Stop'

function Get-Sha256Hex([string]$Path) {
    $algorithm = [System.Security.Cryptography.SHA256]::Create()
    $stream = [System.IO.File]::OpenRead($Path)
    try {
        return ([System.BitConverter]::ToString($algorithm.ComputeHash($stream))).Replace('-', '')
    }
    finally {
        $stream.Dispose()
        $algorithm.Dispose()
    }
}

function Get-AndroidBlobUrls {
    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $listOutput = & npx.cmd --yes vercel@latest blob list --prefix 'android/' --limit 100 2>&1
        $listExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
    if ($listExitCode -ne 0) {
        throw "No se pudo listar las APK publicadas en Vercel Blob.`n$($listOutput | Out-String)"
    }

    return @(
        [regex]::Matches(($listOutput | Out-String), 'https://[^\s]+\.apk') |
            ForEach-Object { $_.Value } |
            Sort-Object -Unique
    )
}

$webRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$repositoryRoot = (Resolve-Path -LiteralPath (Join-Path $webRoot '..')).Path
$mobileBuilds = Join-Path $repositoryRoot 'AlchifyAplicacion\Web\builds'

if ([string]::IsNullOrWhiteSpace($ApkPath)) {
    $latestApk = Get-ChildItem -LiteralPath $mobileBuilds -Filter 'Alchify-*.apk' -File |
        Sort-Object LastWriteTimeUtc -Descending |
        Select-Object -First 1
    if (-not $latestApk) {
        throw "No hay ninguna APK en $mobileBuilds."
    }
    $ApkPath = $latestApk.FullName
}

$resolvedApk = (Resolve-Path -LiteralPath $ApkPath).Path
$apk = Get-Item -LiteralPath $resolvedApk
if ($apk.Extension -ne '.apk') {
    throw "El archivo seleccionado no es una APK: $resolvedApk"
}

if ($apk.BaseName -match '^Alchify-(?<version>.+)-build-(?<build>\d+)$') {
    if ([string]::IsNullOrWhiteSpace($Version)) { $Version = $Matches.version }
    if ([string]::IsNullOrWhiteSpace($BuildNumber)) { $BuildNumber = $Matches.build }
}
if ([string]::IsNullOrWhiteSpace($Version) -or [string]::IsNullOrWhiteSpace($BuildNumber)) {
    throw 'No se pudo determinar la versión y el número de compilación desde el nombre de la APK.'
}

$temporaryEnv = Join-Path $env:TEMP "alchify-vercel-production-$PID.env"
$previousBlobToken = $null
Push-Location -LiteralPath $webRoot
try {
    & npx.cmd --yes vercel@latest env pull $temporaryEnv --environment production --yes | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw 'No se pudieron obtener las credenciales de Vercel Blob.'
    }

    $tokenLine = Get-Content -LiteralPath $temporaryEnv |
        Where-Object { $_ -match '^BLOB_READ_WRITE_TOKEN=' } |
        Select-Object -First 1
    if (-not $tokenLine) {
        throw 'AlchifyWeb no tiene configurado BLOB_READ_WRITE_TOKEN en producción.'
    }
    $blobToken = ($tokenLine -split '=', 2)[1].Trim('"')
    $previousBlobToken = [Environment]::GetEnvironmentVariable('BLOB_READ_WRITE_TOKEN', 'Process')
    [Environment]::SetEnvironmentVariable('BLOB_READ_WRITE_TOKEN', $blobToken, 'Process')

    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $uploadOutput = & npx.cmd --yes vercel@latest blob put $resolvedApk `
            --access public `
            --pathname 'android/Alchify.apk' `
            --allow-overwrite true `
            --cache-control-max-age 60 `
            --content-type 'application/vnd.android.package-archive' `
            --rw-token $blobToken 2>&1
        $uploadExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
    if ($uploadExitCode -ne 0) {
        throw "La subida de la APK a Vercel Blob falló.`n$($uploadOutput | Out-String)"
    }

    $currentBlobUrls = Get-AndroidBlobUrls
    $canonicalBlobUrls = @($currentBlobUrls | Where-Object { $_ -match '/android/Alchify\.apk$' })
    if ($canonicalBlobUrls.Count -ne 1) {
        throw "No se pudo identificar la APK canónica en Vercel Blob. Se esperaba 1 URL y se encontraron $($canonicalBlobUrls.Count)."
    }
    $downloadUrl = $canonicalBlobUrls[0]

    $legacyBlobUrls = @($currentBlobUrls | Where-Object { $_ -ne $downloadUrl })
    foreach ($legacyBlobUrl in $legacyBlobUrls) {
        & npx.cmd --yes vercel@latest blob del $legacyBlobUrl | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "No se pudo eliminar la APK antigua de Vercel Blob: $legacyBlobUrl"
        }
    }

    $manifest = [ordered]@{
        version = $Version
        buildNumber = [string]$BuildNumber
        sizeBytes = $apk.Length
        sha256 = Get-Sha256Hex -Path $resolvedApk
        publishedAt = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
        downloadUrl = $downloadUrl
    }
    $manifestPath = Join-Path $webRoot 'src\data\android-release.json'
    $manifestJson = $manifest | ConvertTo-Json
    $utf8WithoutBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($manifestPath, $manifestJson, $utf8WithoutBom)

    Write-Host "APK publicada: $downloadUrl"
    Write-Host "Manifiesto actualizado: $manifestPath"
}
finally {
    Pop-Location
    if ($null -eq $previousBlobToken) {
        [Environment]::SetEnvironmentVariable('BLOB_READ_WRITE_TOKEN', $null, 'Process')
    }
    else {
        [Environment]::SetEnvironmentVariable('BLOB_READ_WRITE_TOKEN', $previousBlobToken, 'Process')
    }
    if (Test-Path -LiteralPath $temporaryEnv) {
        [System.IO.File]::Delete($temporaryEnv)
    }
}
