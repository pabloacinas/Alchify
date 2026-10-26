param([switch]$NoBuild, [switch]$LocalOnly)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    $arguments = @('scripts/prepare_local_call.py')
    if ($NoBuild) { $arguments += '--no-build' }
    if ($LocalOnly) { $arguments += '--local-only' }
    python @arguments
    if ($LASTEXITCODE -ne 0) { throw 'No se ha podido preparar la llamada. Revisa el error anterior.' }
} finally {
    Pop-Location
}
