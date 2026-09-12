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
Push-Location -LiteralPath $webRoot
try {
    & npx.cmd vercel@latest env pull $temporaryEnv --environment production --yes | Out-Null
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

    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $uploadOutput = & npx.cmd vercel@latest blob put $resolvedApk `
            --access public `
            --pathname 'android/Alchify.apk' `
            --add-random-suffix true `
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

    $uploadText = $uploadOutput | Out-String
    $urlMatch = [regex]::Match($uploadText, 'https://[^\s]+\.apk')
    if (-not $urlMatch.Success) {
        throw 'Vercel Blob no devolvió la URL de la APK publicada.'
    }

    $manifest = [ordered]@{
        version = $Version
        buildNumber = [string]$BuildNumber
        sizeBytes = $apk.Length
        sha256 = Get-Sha256Hex -Path $resolvedApk
        publishedAt = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
        downloadUrl = $urlMatch.Value
    }
    $manifestPath = Join-Path $webRoot 'src\data\android-release.json'
    $manifestJson = $manifest | ConvertTo-Json
    $utf8WithoutBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($manifestPath, $manifestJson, $utf8WithoutBom)

    Write-Host "APK publicada: $($urlMatch.Value)"
    Write-Host "Manifiesto actualizado: $manifestPath"
}
finally {
    Pop-Location
    if (Test-Path -LiteralPath $temporaryEnv) {
        [System.IO.File]::Delete($temporaryEnv)
    }
}
