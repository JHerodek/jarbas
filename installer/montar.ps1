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
$versaoFoundry = '0.14.0.0'
$versaoVozPiper = 'pt_BR-faber-medium'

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

    # Voz neural offline (Piper, pt-BR), para a fala não depender da voz pt-BR do Windows.
    # Revisão fixada no momento da montagem; o MODEL_CARD (licença e origem dos dados da voz) segue junto.
    $pastaVoz = Join-Path $Destino 'modelos\piper'
    New-Item -ItemType Directory -Force -Path $pastaVoz | Out-Null
    $codigoVoz = @'
import sys
from huggingface_hub import HfApi, hf_hub_download
repo, nome, destino = 'rhasspy/piper-voices', sys.argv[1], sys.argv[2]
revisao = HfApi().model_info(repo).sha
arquivos = HfApi().list_repo_files(repo, revision=revisao)
base = next((a[:-len('.onnx')] for a in arquivos if a.endswith('/' + nome + '.onnx')), None)
if base is None:
    vozes = sorted({a.rsplit('/', 1)[-1][:-5] for a in arquivos if a.startswith('pt/pt_BR/') and a.endswith('.onnx')})
    raise SystemExit('Voz %s não existe em %s. Vozes pt_BR disponíveis: %s' % (nome, repo, ', '.join(vozes)))
pasta = base.rsplit('/', 1)[0]
for arq in (base + '.onnx', base + '.onnx.json', pasta + '/MODEL_CARD'):
    if arq in arquivos:
        hf_hub_download(repo, arq, revision=revisao, local_dir=destino + '/_baixado')
        print('baixado', arq)
print(revisao)
'@
    Push-Location $raiz
    try {
        $saidaVoz = & uv run --no-dev python -c $codigoVoz $versaoVozPiper $pastaVoz
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao baixar a voz do Piper.' }
    } finally {
        Pop-Location
    }
    $baixado = Join-Path $pastaVoz '_baixado'
    Get-ChildItem -Path $baixado -Recurse -File | Move-Item -Destination $pastaVoz -Force
    Remove-Item -Recurse -Force $baixado
    if (-not (Test-Path (Join-Path $pastaVoz "$versaoVozPiper.onnx"))) { throw "O modelo $versaoVozPiper.onnx do Piper não foi baixado." }
    if (-not (Test-Path (Join-Path $pastaVoz "$versaoVozPiper.onnx.json"))) { throw "O $versaoVozPiper.onnx.json do Piper não foi baixado." }
    Write-Host "voz piper: $versaoVozPiper (revisão $(([string]($saidaVoz | Select-Object -Last 1)).Trim()))"
    if (Test-Path (Join-Path $pastaVoz 'MODEL_CARD')) {
        Write-Host '--- MODEL_CARD da voz (licença e origem dos dados) ---'
        Get-Content (Join-Path $pastaVoz 'MODEL_CARD') | ForEach-Object { Write-Host $_ }
        Write-Host '--- fim do MODEL_CARD ---'
    }

    # Foundry Local (CLI da Microsoft, modo offline), na versão fixa, com o runtime do Visual C++ de que depende.
    # O instalador do usuário o instala com Add-AppxPackage, sem winget e sem administrador.
    $pastaFoundry = Join-Path $Destino 'foundry'
    New-Item -ItemType Directory -Force -Path $pastaFoundry | Out-Null
    & winget download --id Microsoft.FoundryLocal --exact --version $versaoFoundry --accept-package-agreements --accept-source-agreements --download-directory $pastaFoundry
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao baixar o Foundry Local com o winget.' }
    $pastaDependencias = Join-Path $pastaFoundry 'Dependencies'
    foreach ($zip in @(Get-ChildItem -Path $pastaDependencias -Filter '*.zip' -ErrorAction SilentlyContinue)) {
        Expand-Archive -Path $zip.FullName -DestinationPath (Join-Path $pastaDependencias $zip.BaseName) -Force
        Remove-Item -Force $zip.FullName
    }
    if (-not (Get-ChildItem -Path $pastaFoundry -Filter '*.msix' -File)) { throw 'O pacote do Foundry Local (.msix) não foi baixado.' }
    Get-ChildItem -Path $pastaFoundry -Recurse -File | ForEach-Object { Write-Host "foundry: $($_.FullName.Substring($pastaFoundry.Length)) ($($_.Length) bytes)" }

    # Python, pacotes e Chromium: o PC do usuário instala sem internet (install.ps1 usa --offline).
    # Mesmo caminho de pacotes do CI (uv sync) para encher o cache do uv; o Python vem do uv (gerenciado), não do runner.
    $cacheUv = Join-Path $Destino 'cache-uv'
    $pythonEmbutido = Join-Path $Destino 'python'
    $navegadores = Join-Path $Destino 'navegadores'
    $env:UV_CACHE_DIR = $cacheUv
    $env:UV_PYTHON_INSTALL_DIR = $pythonEmbutido
    $env:UV_LINK_MODE = 'copy'
    $env:PLAYWRIGHT_BROWSERS_PATH = $navegadores
    # O cache só vale para o uv que o gravou (cada versão tem layout próprio: wheels-v6, wheels-v8...). A instalação usa
    # o uv.exe do pacote, então é ele, e não o uv do runner, que enche o cache e faz a conferência offline.
    $uvDoPacote = Join-Path $pastaTools 'uv.exe'
    Write-Host "uv do pacote: $(& $uvDoPacote --version)"
    Push-Location $raiz
    try {
        & $uvDoPacote python install 3.13
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar o Python 3.13 do uv.' }
        # Sem os links (junções) do uv: o Windows do usuário pode bloqueá-los (erro 448). O install.ps1 usa a pasta real.
        Get-ChildItem -Path $pythonEmbutido -Directory | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint } | ForEach-Object { $_.Delete() }
        $pastaPython = Get-ChildItem -Path $pythonEmbutido -Directory | Where-Object { $_.Name -match '^cpython-3\.13\.\d+-' } | Select-Object -First 1
        if (-not $pastaPython) { throw 'Python 3.13 do uv não encontrado no pacote.' }
        Write-Host "python embutido: $($pastaPython.FullName)"
        $pythonDoPacote = Join-Path $pastaPython.FullName 'python.exe'
        # Ambiente novo e vazio: com um .venv já pronto (criado antes, com o cache padrão) o uv não baixaria
        # nada e o cache do pacote ficaria incompleto (faltou o pyasn1 no teste de instalação offline).
        $pastaTemporaria = if ($env:RUNNER_TEMP) { $env:RUNNER_TEMP } else { [IO.Path]::GetTempPath() }
        $ambienteDoCache = Join-Path $pastaTemporaria 'alfred-venv-cache'
        Remove-Item -Recurse -Force $ambienteDoCache -ErrorAction SilentlyContinue
        $env:UV_PROJECT_ENVIRONMENT = $ambienteDoCache
        & $uvDoPacote sync --no-dev --python $pythonDoPacote
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências do Python.' }
        $arquivosDoCache = @(Get-ChildItem -Path $cacheUv -Recurse -File -ErrorAction SilentlyContinue)
        Write-Host "cache-uv: $($arquivosDoCache.Count) arquivos, $([math]::Round(($arquivosDoCache | Measure-Object Length -Sum).Sum / 1MB)) MB"
        Get-ChildItem -Path $cacheUv -Directory | ForEach-Object { Write-Host "  cache-uv\$($_.Name): $(@(Get-ChildItem $_.FullName -Recurse -File -ErrorAction SilentlyContinue).Count) arquivos" }
        $arquivosPiper = @($arquivosDoCache | Where-Object { $_.FullName -match 'piper' })
        Write-Host "cache-uv: $($arquivosPiper.Count) arquivos do piper-tts"
        # Confere já no build o que o instalador fará no PC do usuário: sync sem internet, só pelo cache.
        $ambienteDeConferencia = $ambienteDoCache + '-conferencia'
        Remove-Item -Recurse -Force $ambienteDeConferencia -ErrorAction SilentlyContinue
        $env:UV_PROJECT_ENVIRONMENT = $ambienteDeConferencia
        & $uvDoPacote sync --no-dev --offline --python $pythonDoPacote
        if ($LASTEXITCODE -ne 0) { throw 'O cache de pacotes do instalador está incompleto: o uv sync --offline falhou.' }
        Remove-Item -Recurse -Force $ambienteDeConferencia -ErrorAction SilentlyContinue
        $env:UV_PROJECT_ENVIRONMENT = $ambienteDoCache
        & $uvDoPacote run --no-dev playwright install chromium
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar o Chromium do Playwright.' }
        # Bridge do WhatsApp já compilada (node_modules e dist), para o usuário não precisar do npm.
        & (Join-Path $raiz 'scripts\compilar-bridge.ps1') -Destino (Join-Path $Destino 'bridge')
    } finally {
        Pop-Location
        Remove-Item Env:\UV_CACHE_DIR, Env:\UV_PYTHON_INSTALL_DIR, Env:\UV_LINK_MODE, Env:\PLAYWRIGHT_BROWSERS_PATH, Env:\UV_PROJECT_ENVIRONMENT -ErrorAction SilentlyContinue
    }
    # Aplicativo desktop (Electron em versão fixa pelo package-lock): Alfred.exe com o ícone do Alfred.
    $pastaDesktop = Join-Path $Destino 'desktop'
    & npm --prefix (Join-Path $raiz 'desktop') ci --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar o Electron (npm ci em desktop).' }
    # O postinstall do Electron nem sempre baixa o binário (aqui ele terminava em 1 s): baixa de forma explícita.
    $pastaElectron = Join-Path $raiz 'desktop\node_modules\electron'
    & node (Join-Path $pastaElectron 'install.js')
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao baixar o binário do Electron.' }
    if (-not (Test-Path (Join-Path $pastaElectron 'dist\electron.exe'))) { throw 'dist\electron.exe não existe depois de instalar o Electron.' }
    robocopy (Join-Path $raiz 'desktop\node_modules\electron\dist') $pastaDesktop /E /NFL /NDL /NJH /NJS | Out-Null
    if ($LASTEXITCODE -ge 8) { throw 'Falha ao copiar o Electron.' }
    Rename-Item (Join-Path $pastaDesktop 'electron.exe') 'Alfred.exe'
    Remove-Item -Force (Join-Path $pastaDesktop 'resources\default_app.asar') -ErrorAction SilentlyContinue
    $pastaApp = Join-Path $pastaDesktop 'resources\app'
    New-Item -ItemType Directory -Force -Path $pastaApp | Out-Null
    foreach ($arq in 'package.json', 'main.js', 'logica.js', 'textos.js', 'icone.png', 'icone.ico') {
        Copy-Item -Force (Join-Path $raiz "desktop\$arq") $pastaApp
    }
    # Ícone e nome do executável (rcedit, versão fixa)
    $pastaRcedit = Join-Path $temp 'rcedit'
    New-Item -ItemType Directory -Force -Path $pastaRcedit | Out-Null
    & npm --prefix $pastaRcedit install rcedit@4.0.1 --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar o rcedit.' }
    $codigoRcedit = "require('rcedit')(process.argv[1], { icon: process.argv[2], 'version-string': { ProductName: 'Alfred', FileDescription: 'Alfred', InternalName: 'Alfred', OriginalFilename: 'Alfred.exe' } }).catch((e) => { console.error(e); process.exit(1); })"
    Push-Location $pastaRcedit
    try {
        & node -e $codigoRcedit (Join-Path $pastaDesktop 'Alfred.exe') (Join-Path $raiz 'desktop\icone.ico')
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao trocar o ícone do Alfred.exe.' }
    } finally {
        Pop-Location
    }
    if (-not (Test-Path (Join-Path $pastaDesktop 'Alfred.exe'))) { throw 'desktop\Alfred.exe não foi montado.' }

    [IO.File]::WriteAllText((Join-Path $Destino '.embutido'), 'pacote do instalador')

    # Licenças de terceiros que vão junto (NOTICE aponta para elas)
    $licencas = Join-Path $Destino 'licencas'
    New-Item -ItemType Directory -Force -Path $licencas | Out-Null
    Baixar "https://raw.githubusercontent.com/astral-sh/uv/$versaoUv/LICENSE-MIT" (Join-Path $licencas 'uv-LICENSE-MIT.txt')
    Baixar "https://raw.githubusercontent.com/astral-sh/uv/$versaoUv/LICENSE-APACHE" (Join-Path $licencas 'uv-LICENSE-APACHE.txt')
    Baixar "https://raw.githubusercontent.com/nodejs/node/v$versaoNode/LICENSE" (Join-Path $licencas 'nodejs-LICENSE.txt')
    Copy-Item -Force (Join-Path $pastaDesktop 'LICENSE') (Join-Path $licencas 'electron-LICENSE.txt')
    if (Test-Path (Join-Path $pastaVoz 'MODEL_CARD')) { Copy-Item -Force (Join-Path $pastaVoz 'MODEL_CARD') (Join-Path $licencas 'voz-piper-MODEL_CARD.txt') }
    Copy-Item -Force (Join-Path $pastaDesktop 'LICENSES.chromium.html') (Join-Path $licencas 'chromium-LICENSES.html')
    Write-Host "Pacote montado em $Destino"
} finally {
    Remove-Item -Recurse -Force $temp -ErrorAction SilentlyContinue
}
