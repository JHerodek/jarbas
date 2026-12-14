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

    Write-Host ''
    Write-Host 'Instalação concluída. Para abrir o Alfred, rode: scripts\start.ps1' -ForegroundColor Green
} catch {
    Write-Host ''
    Write-Host "Falha na instalação: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
