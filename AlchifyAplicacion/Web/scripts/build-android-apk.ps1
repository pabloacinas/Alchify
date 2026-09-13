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

$appRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$env:EAS_NO_VCS = '1'
$env:EAS_PROJECT_ROOT = $appRoot

Push-Location -LiteralPath $appRoot
try {
    & npx.cmd eas-cli@latest build --platform android --profile production
    if ($LASTEXITCODE -ne 0) {
        throw "EAS Build terminó con el código $LASTEXITCODE."
    }

    $buildListOutput = & npx.cmd eas-cli@latest build:list `
        --platform android `
        --build-profile production `
        --status finished `
        --limit 1 `
        --json `
        --non-interactive
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo consultar la compilación terminada en EAS."
    }

    $latestBuild = @($buildListOutput | Out-String | ConvertFrom-Json)[0]
    $downloadUrl = $latestBuild.artifacts.buildUrl
    if ([string]::IsNullOrWhiteSpace($downloadUrl)) {
        throw "EAS no devolvió una URL para descargar la APK."
    }

    $version = if ($latestBuild.appVersion) { $latestBuild.appVersion } else { 'sin-version' }
    $buildNumber = if ($latestBuild.appBuildVersion) { $latestBuild.appBuildVersion } else { 'sin-build' }
    $outputDirectory = Join-Path $appRoot 'builds'
    $outputFile = Join-Path $outputDirectory "Alchify-$version-build-$buildNumber.apk"
    New-Item -ItemType Directory -Path $outputDirectory -Force | Out-Null

    Write-Host "Descargando la APK firmada..."
    Invoke-WebRequest -Uri $downloadUrl -OutFile $outputFile
    $apkHash = Get-Sha256Hex -Path $outputFile

    Write-Host ""
    Write-Host "APK guardada en: $outputFile"
    Write-Host "SHA-256: $apkHash"

    $webRoot = (Resolve-Path -LiteralPath (Join-Path $appRoot '..\..\AlchifyWeb')).Path
    $syncScript = Join-Path $webRoot 'scripts\sync-android-apk.ps1'
    if (-not (Test-Path -LiteralPath $syncScript)) {
        throw "No se encontró el script para publicar la APK: $syncScript"
    }

    Write-Host "Publicando la APK para la web..."
    & $syncScript -ApkPath $outputFile -Version $version -BuildNumber $buildNumber
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo sincronizar la APK con AlchifyWeb."
    }
}
finally {
    Pop-Location
}
