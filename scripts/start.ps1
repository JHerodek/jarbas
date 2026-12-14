# Sobe o Alfred (servidor) com um ícone na bandeja do Windows, depois de rodar scripts\install.ps1.
# Uso: powershell -STA -ExecutionPolicy Bypass -File scripts\start.ps1 [-Minimizado]
# -Minimizado: só sobe e mostra o ícone, sem abrir o navegador (usado no início automático com o Windows).
param(
    [switch]$Minimizado
)
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz
$porta = 8765
$url = "http://127.0.0.1:$porta/"

# O ícone da bandeja (Windows Forms) precisa de STA; reabre o script assim quando preciso.
if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
    $argumentos = @('-NoProfile', '-STA', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath)
    if ($Minimizado) { $argumentos += '-Minimizado' }
    & powershell.exe @argumentos
    exit $LASTEXITCODE
}

$script:processo = $null
$script:icone = $null
$script:log = $null
$script:logErros = $null

function Mostrar-Erro([string]$mensagem) {
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [void][System.Windows.Forms.MessageBox]::Show($mensagem, 'Alfred não abriu', 'OK', 'Error')
    } catch { }
}

function Servidor-Pronto {
    $cliente = New-Object Net.Sockets.TcpClient
    try {
        $cliente.Connect('127.0.0.1', $porta)
        return $true
    } catch {
        return $false
    } finally {
        $cliente.Close()
    }
}

function Abrir-Alfred {
    Start-Process $url
}

# O alfred.exe do ambiente é um lançador: o servidor roda num processo filho. /T encerra a árvore toda.
function Encerrar-Servidor {
    if ($script:processo -and -not $script:processo.HasExited) {
        & taskkill.exe /PID $script:processo.Id /T /F | Out-Null
    }
}

$mutex = $null
try {
    if (-not (Test-Path (Join-Path $raiz '.venv'))) {
        throw 'Ambiente do Python não instalado. Rode scripts\install.ps1 primeiro.'
    }
    if (-not (Test-Path (Join-Path $raiz 'frontend\dist\index.html'))) {
        throw 'Interface não compilada. Rode scripts\install.ps1 primeiro.'
    }
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing

    # Uma instância só: se o Alfred já está rodando, abrir de novo só abre a tela.
    $criado = $false
    $mutex = New-Object Threading.Mutex($true, 'Local\Alfred-Bandeja', [ref]$criado)
    if (-not $criado) {
        if (-not $Minimizado) { Abrir-Alfred }
        exit 0
    }

    # Servidor em segundo plano. Sem o uv, que consultaria a internet e o Python do uv a cada abertura.
    # O navegador é aberto por este script (ícone ou abertura manual), não pelo servidor.
    $pastaLogs = Join-Path $env:APPDATA 'Alfred\logs'
    New-Item -ItemType Directory -Force -Path $pastaLogs | Out-Null
    $script:log = Join-Path $pastaLogs 'alfred.log'
    $script:logErros = Join-Path $pastaLogs 'alfred-erros.log'
    $env:ALFRED_SEM_NAVEGADOR = '1'
    $exe = Join-Path $raiz '.venv\Scripts\alfred.exe'
    if (Test-Path $exe) {
        $script:processo = Start-Process -FilePath $exe -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput $script:log -RedirectStandardError $script:logErros
    } else {
        $script:processo = Start-Process -FilePath 'uv' -ArgumentList @('run', 'alfred') -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput $script:log -RedirectStandardError $script:logErros
    }

    # Ícone na bandeja: clique abre a tela; o menu tem Abrir, Ver o registro e Sair.
    $script:icone = New-Object System.Windows.Forms.NotifyIcon
    $arquivoIcone = Join-Path $raiz 'frontend\dist\favicon.ico'
    if (Test-Path $arquivoIcone) {
        $script:icone.Icon = New-Object System.Drawing.Icon($arquivoIcone)
    } else {
        $script:icone.Icon = [System.Drawing.SystemIcons]::Application
    }
    $script:icone.Text = 'Alfred'
    $menu = New-Object System.Windows.Forms.ContextMenuStrip
    $itemAbrir = $menu.Items.Add('Abrir o Alfred')
    $itemAbrir.Font = New-Object System.Drawing.Font($itemAbrir.Font, [System.Drawing.FontStyle]::Bold)
    $itemRegistro = $menu.Items.Add('Ver o registro')
    [void]$menu.Items.Add('-')
    $itemSair = $menu.Items.Add('Sair')
    $script:icone.ContextMenuStrip = $menu
    $script:icone.Visible = $true

    $contexto = New-Object System.Windows.Forms.ApplicationContext
    $itemAbrir.add_Click({ Abrir-Alfred })
    $itemRegistro.add_Click({ Start-Process notepad.exe -ArgumentList "`"$($script:log)`"" })
    $itemSair.add_Click({ $contexto.ExitThread() })
    $script:icone.add_MouseClick({
        param($remetente, $evento)
        if ($evento.Button -eq [System.Windows.Forms.MouseButtons]::Left) { Abrir-Alfred }
    })

    # A cada segundo: abre a tela quando o servidor ficar pronto (abertura manual) e vigia se o servidor caiu.
    $script:abrirQuandoPronto = -not $Minimizado
    $script:tentativas = 0
    $temporizador = New-Object System.Windows.Forms.Timer
    $temporizador.Interval = 1000
    $temporizador.add_Tick({
        if ($script:processo.HasExited) {
            $temporizador.Stop()
            Mostrar-Erro "O Alfred parou (código $($script:processo.ExitCode)). Detalhes em $($script:logErros)"
            $contexto.ExitThread()
            return
        }
        if ($script:abrirQuandoPronto) {
            $script:tentativas++
            if (Servidor-Pronto) {
                $script:abrirQuandoPronto = $false
                Abrir-Alfred
            } elseif ($script:tentativas -ge 90) {
                $script:abrirQuandoPronto = $false
            }
        }
    })
    $temporizador.Start()

    [System.Windows.Forms.Application]::Run($contexto)
    $temporizador.Stop()
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    # O atalho abre esta janela oculta: sem este aviso, a falha passaria em silêncio.
    Mostrar-Erro $_.Exception.Message
    $codigoSaida = 1
} finally {
    Encerrar-Servidor
    if ($script:icone) {
        $script:icone.Visible = $false
        $script:icone.Dispose()
    }
    if ($mutex) {
        try { $mutex.ReleaseMutex() } catch { }
        $mutex.Dispose()
    }
}
if ($codigoSaida) { exit $codigoSaida }
