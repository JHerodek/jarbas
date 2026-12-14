# Compila a bridge do WhatsApp (Baileys) do OpenJarvis na pasta indicada.
# Usado pelo install.ps1 (pasta que o canal lê) e pelo installer\montar.ps1 (pacote do instalador).
param(
    [Parameter(Mandatory = $true)][string]$Destino
)
$ErrorActionPreference = 'Stop'

function Executar([string]$comando, [string[]]$argumentos) {
    & $comando @argumentos
    if ($LASTEXITCODE -ne 0) {
        throw "O comando '$comando $($argumentos -join ' ')' falhou (código $LASTEXITCODE)."
    }
}

# Sem aspas no código Python: o PowerShell remove aspas duplas ao repassar o argumento ao uv.
$saida = & uv run python -c 'import openjarvis.channels.whatsapp_baileys as m; from pathlib import Path; print(Path(m.__file__).resolve().parent)'
if ($LASTEXITCODE -ne 0) { throw 'Não consegui consultar o Python do projeto.' }
$pastaPacote = ([string]($saida | Select-Object -Last 1)).Trim()
$fonteBridge = Join-Path $pastaPacote 'whatsapp_baileys_bridge'
New-Item -ItemType Directory -Force -Path $Destino | Out-Null
Copy-Item -Force -Path (Join-Path $fonteBridge 'package.json'), (Join-Path $fonteBridge 'package-lock.json'), (Join-Path $fonteBridge 'tsconfig.json') -Destination $Destino
Copy-Item -Recurse -Force -Path (Join-Path $fonteBridge 'src') -Destination $Destino
# A versão travada do Baileys (7.0.0-rc.9) não tem DisconnectReason.unknown, e a bridge do OpenJarvis usa esse valor.
# Trocado por 0 na cópia: 0 não é loggedOut (401), então o fallback continua caindo na reconexão, como antes.
$arquivoBridge = Join-Path (Join-Path $Destino 'src') 'bridge.ts'
$codigoBridge = [IO.File]::ReadAllText($arquivoBridge).Replace('DisconnectReason.unknown', '0')
[IO.File]::WriteAllText($arquivoBridge, $codigoBridge, (New-Object Text.UTF8Encoding($false)))
Push-Location $Destino
try {
    Executar 'npm' @('ci')
    Executar 'npx' @('tsc')
} finally {
    Pop-Location
}
