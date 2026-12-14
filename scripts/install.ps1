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

# Atalho do Alfred: abre o aplicativo (desktop\Alfred.exe) quando ele está instalado; senão, o start.ps1 sem janela de terminal.
function Criar-Atalho([string]$caminho, [string]$scriptStart) {
    $shell = New-Object -ComObject WScript.Shell
    $atalho = $shell.CreateShortcut($caminho)
    $app = Join-Path $raiz 'desktop\Alfred.exe'
    if (Test-Path $app) {
        $atalho.TargetPath = $app
        $atalho.IconLocation = "$app,0"
    } else {
        $atalho.TargetPath = 'powershell.exe'
        $atalho.Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$scriptStart`""
    }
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
    # Pacote do instalador .exe (installer\montar.ps1): traz o Foundry Local, o Python, o cache do uv, o Chromium,
    # a interface compilada e a bridge do WhatsApp. Na instalação pelo repositório nada disso existe e tudo é baixado.
    $embutido = Test-Path (Join-Path $raiz '.embutido')
    $exigirEmbutido = $env:ALFRED_EXIGIR_EMBUTIDO -eq '1'

    if (-not (Tem-Comando 'foundry') -and (Test-Path (Join-Path $raiz 'foundry'))) {
        Escrever-Passo 'Instalando o Foundry Local (vem no pacote)'
        try {
            $pastaFoundry = Join-Path $raiz 'foundry'
            $dependencias = @(Get-ChildItem -Path (Join-Path $pastaFoundry 'Dependencies') -Filter '*.msix' -Recurse -ErrorAction SilentlyContinue |
                Where-Object { $_.FullName -match 'x64' } | ForEach-Object { $_.FullName })
            $pacoteFoundry = (Get-ChildItem -Path $pastaFoundry -Filter '*.msix' -File | Select-Object -First 1).FullName
            if ($dependencias.Count -gt 0) {
                Add-AppxPackage -Path $pacoteFoundry -DependencyPath $dependencias
            } else {
                Add-AppxPackage -Path $pacoteFoundry
            }
        } catch {
            Write-Warning "Não consegui instalar o Foundry Local do pacote ($($_.Exception.Message)). Depois, tente: winget install Microsoft.FoundryLocal"
        }
    }
    # O alias do foundry fica em WindowsApps, que pode não estar no PATH desta sessão.
    $pastaAliases = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps'
    if (($env:PATH -split ';') -notcontains $pastaAliases) { $env:PATH = "$pastaAliases;$env:PATH" }
    if (-not (Tem-Comando 'foundry')) {
        Write-Warning 'Foundry Local não encontrado: o modo offline ficará indisponível. Para instalar: winget install Microsoft.FoundryLocal (abra um terminal novo depois).'
    }

    Escrever-Passo 'Instalando as dependências do Python'
    # O uv cria um "link" (junção) cpython-3.13-windows-x86_64-none para a pasta real do Python. Alguns Windows
    # bloqueiam o acesso a esse link (erro 448, "ponto de montagem não confiável"). Por isso o uv recebe o caminho
    # da pasta real, que não passa pelo link.
    function Obter-PythonReal([string]$pasta) {
        $real = Get-ChildItem -Path $pasta -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match '^cpython-3\.13\.\d+-' -and -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) } |
            Sort-Object Name -Descending | Select-Object -First 1
        if (-not $real) { throw "Python 3.13 não encontrado em $pasta." }
        return (Join-Path $real.FullName 'python.exe')
    }
    $cacheUv = Join-Path $raiz 'cache-uv'
    $pythonEmbutido = Join-Path $raiz 'python'
    $syncFeito = $false
    if ((Test-Path $cacheUv) -and (Test-Path $pythonEmbutido)) {
        # Do pacote, sem internet: Python, pacotes e cache vêm junto. Copia em vez de hardlink, para poder apagar o cache.
        try {
            $env:UV_CACHE_DIR = $cacheUv
            $env:UV_PYTHON_INSTALL_DIR = $pythonEmbutido
            $env:UV_LINK_MODE = 'copy'
            Executar 'uv' @('sync', '--no-dev', '--offline', '--python', (Obter-PythonReal $pythonEmbutido))
            $syncFeito = $true
        } catch {
            if ($exigirEmbutido) { throw }
            Write-Warning "Não consegui instalar do pacote ($($_.Exception.Message)). Vou baixar da internet."
        } finally {
            Remove-Item Env:\UV_CACHE_DIR, Env:\UV_PYTHON_INSTALL_DIR, Env:\UV_LINK_MODE -ErrorAction SilentlyContinue
        }
    }
    if (-not $syncFeito) {
        try {
            Executar 'uv' @('sync', '--no-dev')
        } catch {
            Write-Warning "O uv falhou com o Python dele ($($_.Exception.Message)). Vou tentar com o Python na pasta do Alfred."
            $env:UV_PYTHON_INSTALL_DIR = $pythonEmbutido
            try {
                Executar 'uv' @('python', 'install', '3.13')
                Executar 'uv' @('sync', '--no-dev', '--python', (Obter-PythonReal $pythonEmbutido))
            } finally {
                Remove-Item Env:\UV_PYTHON_INSTALL_DIR -ErrorAction SilentlyContinue
            }
        }
    }

    Escrever-Passo 'Instalando o Chromium do Playwright (Outlook Web e Teams Web)'
    $navegadoresEmbutidos = Join-Path $raiz 'navegadores'
    if (Test-Path $navegadoresEmbutidos) {
        $destinoNavegadores = Join-Path $env:LOCALAPPDATA 'ms-playwright'
        New-Item -ItemType Directory -Force -Path $destinoNavegadores | Out-Null
        Copy-Item -Recurse -Force -Path (Join-Path $navegadoresEmbutidos '*') -Destination $destinoNavegadores
    }
    # Com o Chromium já copiado, o comando só confere e não baixa nada.
    Executar 'uv' @('run', 'playwright', 'install', 'chromium')

    if ($embutido -and (Test-Path (Join-Path $raiz 'frontend\dist\index.html'))) {
        Escrever-Passo 'Interface já compilada no pacote'
    } else {
        Escrever-Passo 'Instalando e compilando a interface'
        Executar 'npm' @('--prefix', 'frontend', 'ci')
        Executar 'npm' @('--prefix', 'frontend', 'run', 'build')
    }

    Escrever-Passo 'Preparando a bridge do WhatsApp (Baileys) na pasta que o canal lê'
    # A pasta é a do próprio OpenJarvis: o canal não aceita outro caminho (ver o plano, F7-T10).
    $pastaBridge = Obter-Python 'from openjarvis.channels.whatsapp_baileys import _DEFAULT_RUNTIME_DIR as d; print(d)'
    $bridgeEmbutida = Join-Path $raiz 'bridge'
    if (Test-Path (Join-Path $bridgeEmbutida 'dist\bridge.js')) {
        New-Item -ItemType Directory -Force -Path $pastaBridge | Out-Null
        Copy-Item -Recurse -Force -Path (Join-Path $bridgeEmbutida '*') -Destination $pastaBridge
    } else {
        & (Join-Path $PSScriptRoot 'compilar-bridge.ps1') -Destino $pastaBridge
    }

    if ((Tem-Comando 'foundry') -and ($env:ALFRED_PULAR_MODELO -ne '1')) {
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

    # Voz neural offline (Piper): copia o modelo que veio no pacote para a pasta de dados do Alfred.
    $vozEmbutida = Join-Path $raiz 'modelos\piper'
    if (Test-Path $vozEmbutida) {
        Escrever-Passo 'Copiando a voz pt-BR (Piper) que veio no pacote'
        $destinoVoz = Join-Path $env:APPDATA 'Alfred\voz\piper'
        New-Item -ItemType Directory -Force -Path $destinoVoz | Out-Null
        Get-ChildItem -File $vozEmbutida | Copy-Item -Destination $destinoVoz -Force
    }

    Escrever-Passo 'Conferindo a voz pt-BR do Windows'
    $contagemVozes = 0
    try {
        $contagemVozes = [int](Obter-Python 'from alfred.voice.sapi_windows import SapiWindows; print(len(SapiWindows().vozes()))')
    } catch {
        $contagemVozes = 0
    }
    if ($contagemVozes -eq 0 -and -not (Test-Path $vozEmbutida)) {
        Write-Warning 'Nenhuma voz pt-BR encontrada no Windows. Sem ela, o Alfred segue só em texto. Para instalar: Configurações > Hora e idioma > Fala > Adicionar vozes, e escolha Português (Brasil).'
    }

    Escrever-Passo 'Criando os atalhos "Alfred" (menu Iniciar e área de trabalho)'
    $scriptStart = Join-Path $raiz 'scripts\start.ps1'
    Criar-Atalho (Join-Path ([Environment]::GetFolderPath('Programs')) 'Alfred.lnk') $scriptStart
    Criar-Atalho (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Alfred.lnk') $scriptStart

    if ($embutido) {
        # Já copiados para os lugares de uso: liberam alguns GB no disco.
        foreach ($pasta in 'cache-uv', 'navegadores', 'foundry', 'bridge', 'modelos') {
            Remove-Item -Recurse -Force -Path (Join-Path $raiz $pasta) -ErrorAction SilentlyContinue
        }
    }

    Write-Host ''
    Write-Host 'Instalação concluída. Para abrir o Alfred, use o atalho "Alfred" (ou rode scripts\start.ps1)' -ForegroundColor Green
} catch {
    Write-Host ''
    Write-Host "Falha na instalação: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
