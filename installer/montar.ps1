# Monta a pasta "stage" que o Inno Setup empacota (F7-T12). Roda no CI (windows-latest) ou à mão.
# Baixa uv e Node.js portátil em versões fixas, confere o SHA-256 do Node e junta as licenças.
param(
    [string]$Destino = (Join-Path (Split-Path -Parent $PSScriptRoot) 'stage')
)
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
$versaoUv = '0.11.32'
$versaoNode = '22.24.0'
$versaoNpm = '11.19.0'

function Baixar([string]$url, [string]$arquivo) {
    Invoke-WebRequest -Uri $url -OutFile $arquivo -UseBasicParsing
}

if (Test-Path $Destino) { Remove-Item -Recurse -Force $Destino }
New-Item -ItemType Directory -Force -Path $Destino | Out-Null
$temp = Join-Path $env:TEMP "alfred-montagem-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Force -Path $temp | Out-Null

try {
    # Projeto: o install.ps1 do instalado roda uv sync, npm ci e o build da interface.
    foreach ($item in 'src', 'scripts', 'frontend', 'pyproject.toml', 'uv.lock', 'README.md', 'NOTICE', 'LICENSE') {
        $origem = Join-Path $raiz $item
        $alvo = Join-Path $Destino $item
        if (Test-Path $origem -PathType Container) {
            # Sem node_modules, dist nem caches: o install.ps1 recria o que precisar.
            robocopy $origem $alvo /E /XD node_modules dist __pycache__ .pytest_cache /NFL /NDL /NJH /NJS | Out-Null
            if ($LASTEXITCODE -ge 8) { throw "Falha ao copiar $item (robocopy $LASTEXITCODE)." }
        } else {
            Copy-Item -Force $origem $alvo
        }
    }
    # A interface já compilada também entra (o install.ps1 a recompila no PC do usuário).
    $dist = Join-Path $raiz 'frontend\dist'
    if (-not (Test-Path (Join-Path $dist 'index.html'))) { throw 'Interface não compilada: rode npm --prefix frontend run build antes.' }
    robocopy $dist (Join-Path $Destino 'frontend\dist') /E /NFL /NDL /NJH /NJS | Out-Null
    if ($LASTEXITCODE -ge 8) { throw 'Falha ao copiar a interface compilada.' }

    # uv.exe
    $pastaTools = Join-Path $Destino 'tools'
    New-Item -ItemType Directory -Force -Path $pastaTools | Out-Null
    $zipUv = Join-Path $temp 'uv.zip'
    Baixar "https://github.com/astral-sh/uv/releases/download/$versaoUv/uv-x86_64-pc-windows-msvc.zip" $zipUv
    Expand-Archive -Path $zipUv -DestinationPath (Join-Path $temp 'uv') -Force
    Copy-Item -Force (Join-Path $temp 'uv\uv.exe') (Join-Path $pastaTools 'uv.exe')

    # Node.js portátil, com a versão exata conferida pelo SHA-256 oficial
    $nomeNode = "node-v$versaoNode-win-x64"
    $zipNode = Join-Path $temp "$nomeNode.zip"
    Baixar "https://nodejs.org/dist/v$versaoNode/$nomeNode.zip" $zipNode
    $sumas = Join-Path $temp 'SHASUMS256.txt'
    Baixar "https://nodejs.org/dist/v$versaoNode/SHASUMS256.txt" $sumas
    $esperado = (Select-String -Path $sumas -Pattern " $nomeNode.zip$").Line.Split(' ')[0]
    $real = (Get-FileHash -Algorithm SHA256 $zipNode).Hash
    if ($esperado.ToLower() -ne $real.ToLower()) { throw "SHA-256 do Node.js não confere ($real, esperado $esperado)." }
    Expand-Archive -Path $zipNode -DestinationPath $temp -Force
    $node = Join-Path $Destino 'node'
    Move-Item -Path (Join-Path $temp $nomeNode) -Destination $node

    # npm 11.19 ou novo (o frontend exige; o Node 22 traz uma versão anterior)
    & (Join-Path $node 'node.exe') (Join-Path $node 'node_modules\npm\bin\npm-cli.js') install -g "npm@$versaoNpm" --prefix $node
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao atualizar o npm do pacote.' }

    # Modelo base do faster-whisper (escuta), para a instalação não depender do huggingface.co no PC
    # do usuário (redes que o bloqueiam). Revisão fixada no momento da montagem.
    # Usa a biblioteca huggingface_hub do projeto (a mesma do faster-whisper), que confere tamanhos e hashes.
    $pastaModelo = Join-Path $Destino 'modelos\faster-whisper-base'
    New-Item -ItemType Directory -Force -Path $pastaModelo | Out-Null
    $codigoModelo = "from huggingface_hub import HfApi, snapshot_download; import sys; repo = 'Systran/faster-whisper-base'; rev = HfApi().model_info(repo).sha; snapshot_download(repo, revision=rev, local_dir=sys.argv[1], allow_patterns=['config.json', 'preprocessor_config.json', 'model.bin', 'tokenizer.json', 'vocabulary.*']); print(rev)"
    Push-Location $raiz
    try {
        $saidaModelo = & uv run --no-dev python -c $codigoModelo $pastaModelo
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao baixar o modelo do faster-whisper.' }
    } finally {
        Pop-Location
    }
    $revisao = ([string]($saidaModelo | Select-Object -Last 1)).Trim()
    if (-not (Test-Path (Join-Path $pastaModelo 'model.bin'))) { throw 'O model.bin do faster-whisper não foi baixado.' }
    Remove-Item -Recurse -Force (Join-Path $pastaModelo '.cache') -ErrorAction SilentlyContinue
    [IO.File]::WriteAllText((Join-Path $pastaModelo '.revisao'), $revisao)

    # Licenças de terceiros que vão junto (NOTICE aponta para elas)
    $licencas = Join-Path $Destino 'licencas'
    New-Item -ItemType Directory -Force -Path $licencas | Out-Null
    Baixar "https://raw.githubusercontent.com/astral-sh/uv/$versaoUv/LICENSE-MIT" (Join-Path $licencas 'uv-LICENSE-MIT.txt')
    Baixar "https://raw.githubusercontent.com/astral-sh/uv/$versaoUv/LICENSE-APACHE" (Join-Path $licencas 'uv-LICENSE-APACHE.txt')
    Baixar "https://raw.githubusercontent.com/nodejs/node/v$versaoNode/LICENSE" (Join-Path $licencas 'nodejs-LICENSE.txt')
    Write-Host "Pacote montado em $Destino"
} finally {
    Remove-Item -Recurse -Force $temp -ErrorAction SilentlyContinue
}
