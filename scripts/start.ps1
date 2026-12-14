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

    # Roda o alfred.exe do ambiente direto (sem o uv, que consultaria a internet e o Python do uv a cada abertura).
    # Tudo que ele escreve vai para a tela e para o arquivo de log, que o atalho (janela oculta) não mostra.
    $pastaLogs = Join-Path $env:APPDATA 'Alfred\logs'
    New-Item -ItemType Directory -Force -Path $pastaLogs | Out-Null
    $log = Join-Path $pastaLogs 'alfred.log'
    $exe = Join-Path $raiz '.venv\Scripts\alfred.exe'
    $ErrorActionPreference = 'Continue'
    if (Test-Path $exe) {
        & $exe 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $log
    } else {
        & uv run alfred 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $log
    }
    $codigo = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($codigo -ne 0) {
        throw "O Alfred encerrou com erro (código $codigo). Detalhes em $log"
    }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    # O atalho abre esta janela oculta: sem este aviso, a falha passaria em silêncio.
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Alfred não abriu', 'OK', 'Error')
    } catch { }
    exit 1
}
