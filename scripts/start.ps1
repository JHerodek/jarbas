# Sobe o Alfred (servidor e interface) depois de rodar scripts\install.ps1.
# Uso: powershell -ExecutionPolicy Bypass -File scripts\start.ps1
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

try {
    if (-not (Test-Path (Join-Path $raiz '.venv'))) {
        throw 'Ambiente do Python não instalado. Rode scripts\install.ps1 primeiro.'
    }
    if (-not (Test-Path (Join-Path $raiz 'frontend\dist\index.html'))) {
        throw 'Interface não compilada. Rode scripts\install.ps1 primeiro.'
    }

    & uv run alfred
    if ($LASTEXITCODE -ne 0) {
        throw "O Alfred encerrou com erro (código $LASTEXITCODE)."
    }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
