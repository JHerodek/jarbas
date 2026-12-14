# Passo final do instalador .exe (F7-T12): usa o uv.exe e o Node.js que vêm no pacote e depois
# roda o install.ps1 da pasta instalada. Só precisa de internet para as dependências.
param(
    [Parameter(Mandatory = $true)][string]$Pasta
)
$ErrorActionPreference = 'Stop'
$env:PATH = "$Pasta\tools;$Pasta\node;$env:PATH"
Set-Location $Pasta
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Pasta 'scripts\install.ps1')
exit $LASTEXITCODE
