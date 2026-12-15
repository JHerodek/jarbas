'use strict';
// Aplicativo desktop do Alfred (Electron): janela própria, bandeja e início com o Windows.
// O servidor (alfred.exe) roda escondido; a janela carrega a tela servida por ele.

const { app, BrowserWindow, Menu, Tray, dialog, nativeImage, session, shell } = require('electron');
const { spawn, spawnSync } = require('node:child_process');
const fs = require('node:fs');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');

const logica = require('./logica');
const textos = require('./textos');

const PORTA = Number(process.env.ALFRED_PORTA || logica.PORTA_PADRAO);
const URL_LOCAL = logica.urlLocal(PORTA);
const ICONE = path.join(__dirname, 'icone.png');
const CAMINHO_LOG = logica.caminhoLog(process.env, process.platform, os.homedir());

let janela = null;
let bandeja = null;
let servidor = null; // processo filho, só se foi este app que o subiu
let saindo = false;
let servidorPronto = false;

// Começa oculto só no início automático; um segundo disparo do app antes de ficar pronto desfaz isso.
let iniciarOculto = logica.iniciaMinimizado(process.argv);

function checarSaude() {
  return new Promise((resolve) => {
    const req = http.get({ host: logica.HOST, port: PORTA, path: '/health', timeout: 1500 }, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
  });
}

function mostrarErro(mensagem) {
  dialog.showErrorBox(textos.erros.titulo, mensagem);
}

function subirServidor() {
  const raiz = logica.raizDoAlfred({
    execPath: process.execPath,
    dirnameDesktop: __dirname,
    empacotado: app.isPackaged || path.basename(process.execPath).toLowerCase() === 'alfred.exe',
    env: process.env,
  });
  const { comando, args } = logica.comandoServidor({ raiz, plataforma: process.platform, env: process.env });
  fs.mkdirSync(path.dirname(CAMINHO_LOG), { recursive: true });
  const log = fs.openSync(CAMINHO_LOG, 'a');
  servidor = spawn(comando, args, {
    cwd: raiz,
    windowsHide: true,
    stdio: ['ignore', log, log],
    env: { ...process.env, ALFRED_SEM_NAVEGADOR: '1', PYTHONUTF8: '1' },
  });
  servidor.on('error', () => {
    servidor = null;
    if (!saindo) {
      mostrarErro(textos.erros.servidorNaoSubiu(CAMINHO_LOG));
      sair();
    }
  });
  servidor.on('exit', () => {
    servidor = null;
    if (!saindo) {
      mostrarErro(textos.erros.servidorCaiu(CAMINHO_LOG));
      sair();
    }
  });
}

function encerrarServidor() {
  if (!servidor || servidor.pid === undefined) return;
  const { comando, args } = logica.comandoEncerrar(servidor.pid, process.platform);
  const proc = servidor;
  servidor = null;
  try {
    spawnSync(comando, args, { windowsHide: true, timeout: 10000 });
  } catch {
    proc.kill();
  }
}

function sair() {
  saindo = true;
  encerrarServidor();
  app.quit();
}

function criarJanela() {
  janela = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 960,
    minHeight: 600,
    show: false,
    title: textos.titulo,
    icon: ICONE,
    backgroundColor: '#05090d',
    autoHideMenuBar: true,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true },
  });
  janela.removeMenu();
  janela.loadURL(URL_LOCAL);
  if (!iniciarOculto) janela.once('ready-to-show', () => janela.show());

  // O X esconde na bandeja; só "Sair" encerra.
  janela.on('close', (evento) => {
    if (!saindo) {
      evento.preventDefault();
      janela.hide();
    }
  });
  // Nada de navegar para fora do servidor local dentro da janela: links externos vão ao navegador padrão.
  janela.webContents.on('will-navigate', (evento, url) => {
    if (logica.ehOrigemLocal(url, PORTA)) return;
    evento.preventDefault();
    if (logica.ehLinkExterno(url, PORTA)) shell.openExternal(url);
  });
  janela.webContents.setWindowOpenHandler(({ url }) => {
    if (logica.ehLinkExterno(url, PORTA)) shell.openExternal(url);
    return { action: 'deny' };
  });
}

function janelaViva() {
  return janela !== null && !janela.isDestroyed();
}

function abrirJanela() {
  const acao = logica.acaoAoAbrir({ servidorPronto, janelaViva: janelaViva() });
  if (acao === 'adiar') {
    // O servidor ainda sobe: a janela abre (visível) assim que ele responder.
    iniciarOculto = false;
    return;
  }
  if (acao === 'criar') criarJanela();
  if (janela.isMinimized()) janela.restore();
  janela.show();
  janela.focus();
}

function iniciarComWindows() {
  return app.getLoginItemSettings().openAtLogin;
}

function definirIniciarComWindows(ligado) {
  app.setLoginItemSettings({ openAtLogin: ligado, args: ['--minimizado'] });
}

function criarBandeja() {
  bandeja = new Tray(nativeImage.createFromPath(ICONE).resize({ width: 16, height: 16 }));
  bandeja.setToolTip(textos.bandeja.dica);
  const montar = () =>
    Menu.buildFromTemplate([
      { label: textos.bandeja.abrir, click: abrirJanela },
      { label: textos.bandeja.registro, click: () => shell.showItemInFolder(CAMINHO_LOG) },
      {
        label: textos.bandeja.iniciarComWindows,
        type: 'checkbox',
        checked: iniciarComWindows(),
        click: (item) => {
          definirIniciarComWindows(item.checked);
          bandeja.setContextMenu(montar());
        },
      },
      { type: 'separator' },
      { label: textos.bandeja.sair, click: sair },
    ]);
  bandeja.setContextMenu(montar());
  bandeja.on('click', abrirJanela);
}

// Primeira execução: liga o início com o Windows (o usuário desliga pelo menu da bandeja).
function configurarInicioAutomatico() {
  if (process.platform !== 'win32' || !app.isPackaged) return;
  const marca = path.join(app.getPath('userData'), 'inicio-configurado');
  if (fs.existsSync(marca)) return;
  definirIniciarComWindows(true);
  fs.mkdirSync(path.dirname(marca), { recursive: true });
  fs.writeFileSync(marca, '1');
}

function restringirPermissoes() {
  const sessao = session.defaultSession;
  sessao.setPermissionRequestHandler((contents, permissao, retorno, detalhes) => {
    retorno(logica.permissaoPermitida(permissao, detalhes.requestingUrl || contents.getURL(), PORTA));
  });
  sessao.setPermissionCheckHandler((contents, permissao, origem) =>
    logica.permissaoPermitida(permissao, origem, PORTA),
  );
}

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on('second-instance', abrirJanela);
  // Fechar todas as janelas não encerra: o app continua na bandeja.
  app.on('window-all-closed', () => {});
  app.on('before-quit', () => {
    saindo = true;
    encerrarServidor();
  });

  app.whenReady().then(async () => {
    restringirPermissoes();
    criarBandeja();
    configurarInicioAutomatico();
    if (!(await checarSaude())) {
      subirServidor();
      const subiu = await logica.esperarServidor(async () => (servidor ? checarSaude() : false), {
        tentativas: 240,
      });
      if (!subiu) {
        if (!saindo) mostrarErro(textos.erros.servidorNaoSubiu(CAMINHO_LOG));
        sair();
        return;
      }
    }
    servidorPronto = true;
    if (!janelaViva()) criarJanela();
  });
}
