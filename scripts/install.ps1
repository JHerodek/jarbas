# Instalação do Alfred no Windows, sem permissão de administrador.
# Uso: powershell -ExecutionPolicy Bypass -File scripts\install.ps1
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

function Escrever-Passo([string]$texto) {
    Write-Host ''
    Write-Host "==> $texto" -ForegroundColor Cyan
}

function Tem-Comando([string]$nome) {
    return [bool](Get-Command $nome -ErrorAction SilentlyContinue)
}

function Executar([string]$comando, [string[]]$argumentos) {
    & $comando @argumentos
    if ($LASTEXITCODE -ne 0) {
        throw "O comando '$comando $($argumentos -join ' ')' falhou (código $LASTEXITCODE)."
    }
}

# Roda um trecho de Python no ambiente do projeto e devolve a última linha da saída.
function Obter-Python([string]$codigo) {
    $saida = & uv run python -c $codigo
    if ($LASTEXITCODE -ne 0) {
        throw 'Não consegui consultar o Python do projeto.'
    }
    return ([string]($saida | Select-Object -Last 1)).Trim()
}

# Atalho que abre o start.ps1 sem janela de terminal.
function Criar-Atalho([string]$caminho, [string]$scriptStart) {
    $shell = New-Object -ComObject WScript.Shell
    $atalho = $shell.CreateShortcut($caminho)
    $atalho.TargetPath = 'powershell.exe'
    $atalho.Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$scriptStart`""
    $atalho.WorkingDirectory = $raiz
    $atalho.Save()
}

try {
    Escrever-Passo 'Verificando as ferramentas'
    if (-not (Tem-Comando 'uv')) {
        throw 'uv não encontrado. Instale-o seguindo https://docs.astral.sh/uv/, abra um terminal novo e rode este script de novo.'
    }
    if (-not (Tem-Comando 'node') -or -not (Tem-Comando 'npm')) {
        throw 'Node.js não encontrado. Ele é necessário para compilar a interface e para o WhatsApp. Instale sem administrador com: winget install OpenJS.NodeJS.LTS  (abra um terminal novo depois).'
    }
    # O frontend exige Node 22.22 ou novo e npm 11.19 ou novo (engine-strict no .npmrc).
    $versaoNode = [version]((& node --version) -replace '^v', '')
    if ($versaoNode -lt [version]'22.22.0') {
        throw "Node.js $versaoNode é antigo para este projeto. Instale o LTS atual com: winget install OpenJS.NodeJS.LTS  (abra um terminal novo depois)."
    }
    $versaoNpm = [version](& npm --version)
    if ($versaoNpm -lt [version]'11.19.0') {
        throw "npm $versaoNpm é antigo para este projeto. Atualize com: npm install -g npm@11  (abra um terminal novo depois)."
    }
    if (-not (Tem-Comando 'foundry')) {
        Write-Warning 'Foundry Local não encontrado: o modo offline ficará indisponível. Para instalar: winget install Microsoft.FoundryLocal (abra um terminal novo depois).'
    }

    Escrever-Passo 'Instalando as dependências do Python'
    Executar 'uv' @('sync', '--no-dev')

    Escrever-Passo 'Instalando o Chromium do Playwright (Outlook Web e Teams Web)'
    Executar 'uv' @('run', 'playwright', 'install', 'chromium')

    Escrever-Passo 'Instalando e compilando a interface'
    Executar 'npm' @('--prefix', 'frontend', 'ci')
    Executar 'npm' @('--prefix', 'frontend', 'run', 'build')

    Escrever-Passo 'Compilando a bridge do WhatsApp (Baileys) na pasta que o canal lê'
    # A pasta é a do próprio OpenJarvis: o canal não aceita outro caminho (ver o plano, F7-T10).
    $pastaBridge = Obter-Python 'from openjarvis.channels.whatsapp_baileys import _DEFAULT_RUNTIME_DIR as d; print(d)'
    # Sem aspas no código Python: o PowerShell remove aspas duplas ao repassar o argumento ao uv.
    $pastaPacote = Obter-Python 'import openjarvis.channels.whatsapp_baileys as m; from pathlib import Path; print(Path(m.__file__).resolve().parent)'
    $fonteBridge = Join-Path $pastaPacote 'whatsapp_baileys_bridge'
    New-Item -ItemType Directory -Force -Path $pastaBridge | Out-Null
    Copy-Item -Force -Path (Join-Path $fonteBridge 'package.json'), (Join-Path $fonteBridge 'package-lock.json'), (Join-Path $fonteBridge 'tsconfig.json') -Destination $pastaBridge
    Copy-Item -Recurse -Force -Path (Join-Path $fonteBridge 'src') -Destination $pastaBridge
    # A versão travada do Baileys (7.0.0-rc.9) não tem DisconnectReason.unknown, e a bridge do OpenJarvis usa esse valor.
    # Trocado por 0 na cópia: 0 não é loggedOut (401), então o fallback continua caindo na reconexão, como antes.
    $arquivoBridge = Join-Path (Join-Path $pastaBridge 'src') 'bridge.ts'
    $codigoBridge = [IO.File]::ReadAllText($arquivoBridge).Replace('DisconnectReason.unknown', '0')
    [IO.File]::WriteAllText($arquivoBridge, $codigoBridge, (New-Object Text.UTF8Encoding($false)))
    Push-Location $pastaBridge
    try {
        Executar 'npm' @('ci')
        Executar 'npx' @('tsc')
    } finally {
        Pop-Location
    }

    if (Tem-Comando 'foundry') {
        Escrever-Passo 'Baixando o modelo qwen3-4b do Foundry Local (modo offline)'
        try {
            Executar 'foundry' @('model', 'download', 'qwen3-4b')
        } catch {
            Write-Warning "Não consegui baixar o qwen3-4b agora ($($_.Exception.Message)). Depois, tente: foundry model download qwen3-4b"
        }
    }

    # Instalador .exe: o modelo vem no pacote (modelos\faster-whisper-base) e é copiado para o cache do
    # Hugging Face, no layout que o faster-whisper procura. Sem internet para o huggingface.co, ele usa o cache.
    $modeloEmbutido = Join-Path $raiz 'modelos\faster-whisper-base'
    $somenteCache = 'False'
    if (Test-Path (Join-Path $modeloEmbutido 'model.bin')) {
        Escrever-Passo 'Copiando o modelo base do faster-whisper (escuta) que veio no pacote'
        $revisao = ([IO.File]::ReadAllText((Join-Path $modeloEmbutido '.revisao'))).Trim()
        $cacheHub = Obter-Python 'from huggingface_hub.constants import HF_HUB_CACHE; print(HF_HUB_CACHE)'
        $repoCache = Join-Path $cacheHub 'models--Systran--faster-whisper-base'
        $snapshot = Join-Path $repoCache "snapshots\$revisao"
        New-Item -ItemType Directory -Force -Path $snapshot, (Join-Path $repoCache 'refs') | Out-Null
        Get-ChildItem -File $modeloEmbutido | Where-Object { $_.Name -ne '.revisao' } | Copy-Item -Destination $snapshot -Force
        [IO.File]::WriteAllText((Join-Path $repoCache 'refs\main'), $revisao)
        $somenteCache = 'True'
    }

    Escrever-Passo 'Baixando o modelo base do faster-whisper (escuta)'
    # Falha de rede aqui (ex.: TLS interceptado pela rede da empresa) não derruba a instalação:
    # o modelo também baixa no primeiro uso da escuta.
    try {
        Executar 'uv' @('run', 'python', '-c', "from faster_whisper import WhisperModel; WhisperModel('base', device='cpu', compute_type='int8', local_files_only=$somenteCache)")
    } catch {
        Write-Warning "Não consegui baixar o modelo base do faster-whisper agora ($($_.Exception.Message)). A escuta fica indisponível até o modelo ser baixado. Depois, rode de novo este script ou: uv run python -c `"from faster_whisper import WhisperModel; WhisperModel('base', device='cpu', compute_type='int8')`""
    }

    Escrever-Passo 'Conferindo a voz pt-BR do Windows'
    $contagemVozes = 0
    try {
        $contagemVozes = [int](Obter-Python 'from alfred.voice.sapi_windows import SapiWindows; print(len(SapiWindows().vozes()))')
    } catch {
        $contagemVozes = 0
    }
    if ($contagemVozes -eq 0) {
        Write-Warning 'Nenhuma voz pt-BR encontrada no Windows. Sem ela, o Alfred segue só em texto. Para instalar: Configurações > Hora e idioma > Fala > Adicionar vozes, e escolha Português (Brasil).'
    }

    Escrever-Passo 'Criando os atalhos "Alfred" (menu Iniciar e área de trabalho)'
    $scriptStart = Join-Path $raiz 'scripts\start.ps1'
    Criar-Atalho (Join-Path ([Environment]::GetFolderPath('Programs')) 'Alfred.lnk') $scriptStart
    Criar-Atalho (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Alfred.lnk') $scriptStart

    Write-Host ''
    Write-Host 'Instalação concluída. Para abrir o Alfred, rode: scripts\start.ps1' -ForegroundColor Green
} catch {
    Write-Host ''
    Write-Host "Falha na instalação: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
