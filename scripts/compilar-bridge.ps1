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
# Ajustes na cópia da bridge. Cada troca é conferida: se o OpenJarvis mudar o texto, o build para
# em vez de gerar uma bridge sem o ajuste.
function Trocar-Texto([string]$codigo, [string]$antigo, [string]$novo) {
    if (-not $codigo.Contains($antigo)) { throw "A bridge do OpenJarvis mudou: não achei '$antigo'." }
    return $codigo.Replace($antigo, $novo)
}
$arquivoBridge = Join-Path (Join-Path $Destino 'src') 'bridge.ts'
$codigoBridge = [IO.File]::ReadAllText($arquivoBridge)
# 1) A versão travada do Baileys (7.0.0-rc.9) não tem DisconnectReason.unknown, e a bridge do OpenJarvis usa
# esse valor. Trocado por 0: 0 não é loggedOut (401), então o fallback continua caindo na reconexão.
$codigoBridge = Trocar-Texto $codigoBridge 'DisconnectReason.unknown' '0'
# 2) A versão do WhatsApp Web que vem fixa no Baileys fica velha (a do rc.9 é a 2.3000.1027934701, a atual passa
# de 2.3000.1058xxxxxx) e o WhatsApp recusa a conexão sem avisar: a bridge reconecta para sempre e nunca emite o
# QR. A atual é buscada ao iniciar; se a busca falhar, o Baileys devolve a que vem no pacote.
$codigoBridge = Trocar-Texto $codigoBridge '  useMultiFileAuthState,' @'
  useMultiFileAuthState,
  fetchLatestBaileysVersion,
'@
$codigoBridge = Trocar-Texto $codigoBridge 'const { state, saveCreds } = await useMultiFileAuthState(authDir);' @'
const { state, saveCreds } = await useMultiFileAuthState(authDir);

  const versaoWeb = await fetchLatestBaileysVersion();
  process.stderr.write(
    `WhatsApp Web versao ${versaoWeb.version.join(".")} (atual: ${versaoWeb.isLatest})\n`,
  );
'@
$codigoBridge = Trocar-Texto $codigoBridge 'printQRInTerminal: false,' @'
printQRInTerminal: false,
      version: versaoWeb.version,
'@
# 3) O motivo do fechamento vai para o stderr (o Alfred o grava no log) e a reconexão espera 3 s: sem isso o
# laço refaz a conexão milhares de vezes por segundo quando o WhatsApp recusa.
$codigoBridge = Trocar-Texto $codigoBridge 'if (statusCode === DisconnectReason.loggedOut) {' @'
process.stderr.write(`Conexao fechada (codigo ${statusCode})\n`);
        if (statusCode === DisconnectReason.loggedOut) {
'@
$codigoBridge = Trocar-Texto $codigoBridge '          startSocket();' '          setTimeout(startSocket, 3000);'
[IO.File]::WriteAllText($arquivoBridge, $codigoBridge, (New-Object Text.UTF8Encoding($false)))
Push-Location $Destino
try {
    Executar 'npm' @('ci')
    Executar 'npx' @('tsc')
} finally {
    Pop-Location
}
