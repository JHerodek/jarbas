'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const l = require('../logica.js');

test('urlLocal aponta para o servidor do Alfred', () => {
  assert.equal(l.urlLocal(), 'http://127.0.0.1:8765/');
});

test('ehOrigemLocal aceita só o servidor local na porta certa', () => {
  assert.equal(l.ehOrigemLocal('http://127.0.0.1:8765/chat'), true);
  assert.equal(l.ehOrigemLocal('http://localhost:8765/'), true);
  assert.equal(l.ehOrigemLocal('http://127.0.0.1:9999/'), false);
  assert.equal(l.ehOrigemLocal('https://127.0.0.1:8765/'), false);
  assert.equal(l.ehOrigemLocal('http://127.0.0.1.evil.com:8765/'), false);
  assert.equal(l.ehOrigemLocal('isso não é url'), false);
});

test('ehLinkExterno só vale para http(s) fora do servidor local', () => {
  assert.equal(l.ehLinkExterno('https://aistudio.google.com/apikey'), true);
  assert.equal(l.ehLinkExterno('http://127.0.0.1:8765/x'), false);
  assert.equal(l.ehLinkExterno('file:///C:/Windows/System32/calc.exe'), false);
  assert.equal(l.ehLinkExterno('javascript:alert(1)'), false);
  assert.equal(l.ehLinkExterno('ms-settings:speech'), false);
});

test('microfone só para a origem local; nada mais é permitido', () => {
  assert.equal(l.permissaoPermitida('media', 'http://127.0.0.1:8765/'), true);
  assert.equal(l.permissaoPermitida('media', 'https://outro.site/'), false);
  assert.equal(l.permissaoPermitida('geolocation', 'http://127.0.0.1:8765/'), false);
  assert.equal(l.permissaoPermitida('notifications', 'http://127.0.0.1:8765/'), false);
});

test('iniciaMinimizado reconhece o argumento do início com o Windows', () => {
  assert.equal(l.iniciaMinimizado(['Alfred.exe', '--minimizado']), true);
  assert.equal(l.iniciaMinimizado(['Alfred.exe']), false);
});

test('raizDoAlfred: instalado fica acima de desktop; em desenvolvimento, acima da pasta desktop', () => {
  const instalado = l.raizDoAlfred({
    execPath: path.join('C:', 'Alfred', 'desktop', 'Alfred.exe'),
    dirnameDesktop: '/x',
    empacotado: true,
    env: {},
  });
  assert.equal(instalado, path.resolve(path.join('C:', 'Alfred')));
  const dev = l.raizDoAlfred({ execPath: '/usr/bin/electron', dirnameDesktop: '/repo/desktop', empacotado: false, env: {} });
  assert.equal(dev, path.resolve('/repo'));
  assert.equal(l.raizDoAlfred({ execPath: '', dirnameDesktop: '', empacotado: true, env: { ALFRED_RAIZ: '/r' } }), '/r');
});

test('comandoServidor usa o alfred.exe do ambiente no Windows e respeita o override de testes', () => {
  const win = l.comandoServidor({ raiz: 'C:\\Alfred', plataforma: 'win32', env: {} });
  assert.match(win.comando, /\.venv[\\/]Scripts[\\/]alfred\.exe$/);
  const teste = l.comandoServidor({
    raiz: '/r',
    plataforma: 'linux',
    env: { ALFRED_SERVIDOR: 'node', ALFRED_SERVIDOR_ARGS: '["fake.js"]' },
  });
  assert.deepEqual(teste, { comando: 'node', args: ['fake.js'] });
});

test('caminhoLog fica na pasta de dados do Alfred', () => {
  const log = l.caminhoLog({ APPDATA: 'C:\\Users\\u\\AppData\\Roaming' }, 'win32', 'C:\\Users\\u');
  assert.match(log, /Alfred[\\/]logs[\\/]alfred\.log$/);
});

test('comandoEncerrar mata a árvore inteira no Windows', () => {
  assert.deepEqual(l.comandoEncerrar(42, 'win32'), { comando: 'taskkill', args: ['/PID', '42', '/T', '/F'] });
  assert.equal(l.comandoEncerrar(42, 'linux').comando, 'kill');
});

test('esperarServidor desiste depois das tentativas e para quando responde', async () => {
  let chamadas = 0;
  const sem = async () => {};
  assert.equal(await l.esperarServidor(async () => ++chamadas >= 3, { esperar: sem }), true);
  assert.equal(chamadas, 3);
  chamadas = 0;
  assert.equal(await l.esperarServidor(async () => { chamadas += 1; return false; }, { tentativas: 4, esperar: sem }), false);
  assert.equal(chamadas, 4);
});

test('acaoAoAbrir não cria janela antes de o servidor responder (evita a janela preta duplicada)', () => {
  assert.equal(l.acaoAoAbrir({ servidorPronto: false, janelaViva: false }), 'adiar');
  assert.equal(l.acaoAoAbrir({ servidorPronto: false, janelaViva: true }), 'adiar');
});

test('acaoAoAbrir cria a janela só quando não há uma viva e mostra a que existe', () => {
  assert.equal(l.acaoAoAbrir({ servidorPronto: true, janelaViva: false }), 'criar');
  assert.equal(l.acaoAoAbrir({ servidorPronto: true, janelaViva: true }), 'mostrar');
});
