'use strict';
// Funções puras do aplicativo desktop do Alfred. Sem Electron aqui: tudo testável com `node --test`.

const path = require('node:path');

const HOST = '127.0.0.1';
const PORTA_PADRAO = 8765;

function urlLocal(porta = PORTA_PADRAO) {
  return `http://${HOST}:${porta}/`;
}

/** Verdadeiro para endereços do próprio servidor do Alfred (127.0.0.1 ou localhost, na porta dele). */
function ehOrigemLocal(url, porta = PORTA_PADRAO) {
  try {
    const u = new URL(url);
    return (
      u.protocol === 'http:' &&
      (u.hostname === HOST || u.hostname === 'localhost') &&
      Number(u.port || 80) === Number(porta)
    );
  } catch {
    return false;
  }
}

/** Links que devem abrir no navegador padrão: só http e https fora do servidor local. */
function ehLinkExterno(url, porta = PORTA_PADRAO) {
  try {
    const u = new URL(url);
    return (u.protocol === 'http:' || u.protocol === 'https:') && !ehOrigemLocal(url, porta);
  } catch {
    return false;
  }
}

/** O microfone é a única permissão concedida, e só para a origem local. */
function permissaoPermitida(permissao, origem, porta = PORTA_PADRAO) {
  return permissao === 'media' && ehOrigemLocal(origem, porta);
}

/** Início com `--minimizado` (vindo do Windows): sobe direto na bandeja, sem janela. */
function iniciaMinimizado(argv) {
  return argv.includes('--minimizado');
}

/** Raiz do Alfred instalado: a pasta acima de `desktop\Alfred.exe`. Em desenvolvimento, a raiz do repositório. */
function raizDoAlfred({ execPath, dirnameDesktop, empacotado, env }) {
  if (env.ALFRED_RAIZ) return env.ALFRED_RAIZ;
  return empacotado ? path.resolve(path.dirname(execPath), '..') : path.resolve(dirnameDesktop, '..');
}

/** Comando do servidor. `ALFRED_SERVIDOR` existe para testes; no Windows usa o executável do ambiente virtual. */
function comandoServidor({ raiz, plataforma, env }) {
  if (env.ALFRED_SERVIDOR) {
    return { comando: env.ALFRED_SERVIDOR, args: JSON.parse(env.ALFRED_SERVIDOR_ARGS || '[]') };
  }
  if (plataforma === 'win32') {
    return { comando: path.join(raiz, '.venv', 'Scripts', 'alfred.exe'), args: [] };
  }
  return { comando: 'uv', args: ['run', 'alfred'] };
}

function pastaLogs(env, plataforma, home) {
  const base = plataforma === 'win32' ? env.APPDATA || path.join(home, 'AppData', 'Roaming') : path.join(home, '.alfred');
  return path.join(base, 'Alfred', 'logs');
}

function caminhoLog(env, plataforma, home) {
  return path.join(pastaLogs(env, plataforma, home), 'alfred.log');
}

/** Como encerrar o servidor e os filhos dele (o Chromium do Playwright, a bridge do WhatsApp). */
function comandoEncerrar(pid, plataforma) {
  if (plataforma === 'win32') return { comando: 'taskkill', args: ['/PID', String(pid), '/T', '/F'] };
  return { comando: 'kill', args: ['-TERM', String(pid)] };
}

const dormir = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Espera `checar()` devolver verdadeiro. Devolve false se esgotar as tentativas. */
async function esperarServidor(checar, { tentativas = 120, intervaloMs = 500, esperar = dormir } = {}) {
  for (let i = 0; i < tentativas; i += 1) {
    if (await checar()) return true;
    await esperar(intervaloMs);
  }
  return false;
}

/**
 * O que fazer quando pedem para abrir a janela (segundo disparo do app, bandeja).
 * Antes de o servidor responder não se cria janela: ela carregaria uma página que ainda não
 * existe e ficaria preta, e a janela criada depois seria uma segunda.
 */
function acaoAoAbrir({ servidorPronto, janelaViva }) {
  if (!servidorPronto) return 'adiar';
  return janelaViva ? 'mostrar' : 'criar';
}

module.exports = {
  acaoAoAbrir,
  HOST,
  PORTA_PADRAO,
  urlLocal,
  ehOrigemLocal,
  ehLinkExterno,
  permissaoPermitida,
  iniciaMinimizado,
  raizDoAlfred,
  comandoServidor,
  pastaLogs,
  caminhoLog,
  comandoEncerrar,
  esperarServidor,
};
