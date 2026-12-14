# Passo final do instalador .exe (F7-T12): usa o uv.exe e o Node.js que vêm no pacote e depois
# roda o install.ps1 da pasta instalada. Python, pacotes, Chromium, Foundry e a bridge vêm no pacote;
# só o modelo qwen3-4b do Foundry é baixado na hora.
# Tudo fica num log em %LOCALAPPDATA%\Alfred\instalacao.log, e erro nunca fecha a janela sem aviso.
param(
    [Parameter(Mandatory = $true)][string]$Pasta,
    # Instalação silenciosa (/VERYSILENT): ninguém aperta Enter, então não pausa no final.
    [switch]$Silencioso
)
$ErrorActionPreference = 'Stop'
$pastaLog = Join-Path $env:LOCALAPPDATA 'Alfred'
New-Item -ItemType Directory -Force -Path $pastaLog | Out-Null
$log = Join-Path $pastaLog 'instalacao.log'
Start-Transcript -Path $log -Force | Out-Null
try {
    $env:PATH = "$Pasta\tools;$Pasta\node;$env:PATH"
    Set-Location $Pasta
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Pasta 'scripts\install.ps1')
    if ($LASTEXITCODE -ne 0) {
        throw "O install.ps1 terminou com código $LASTEXITCODE."
    }
    Write-Host ''
    Write-Host 'Alfred instalado. Abra o atalho "Alfred" no menu Iniciar.' -ForegroundColor Green
    $codigo = 0
} catch {
    Write-Host ''
    Write-Host "A instalação falhou: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "O log completo está em: $log" -ForegroundColor Yellow
    $codigo = 1
}
if (-not $Silencioso) { Read-Host 'Pressione Enter para fechar esta janela' | Out-Null }
try { Stop-Transcript | Out-Null } catch { }
exit $codigo
