'use strict';
// Abre o app de verdade: janela, /health, X esconde, Sair fecha a porta e o servidor filho.
const assert = require('node:assert/strict');
const http = require('node:http');
const path = require('node:path');
const { _electron: electron } = require('playwright-core');

const PORTA = 18765;
const get = (caminho) =>
  new Promise((resolve) => {
    const req = http.get({ host: '127.0.0.1', port: PORTA, path: caminho, timeout: 1000 }, (res) => {
      res.resume();
      resolve(res.statusCode);
    });
    req.on('error', () => resolve(null));
    req.on('timeout', () => { req.destroy(); resolve(null); });
  });
const esperar = async (cond, ms = 15000) => {
  const fim = Date.now() + ms;
  while (Date.now() < fim) {
    if (await cond()) return true;
    await new Promise((r) => setTimeout(r, 200));
  }
  return false;
};

(async () => {
  const app = await electron.launch({
    args: [path.join(__dirname, '..'), '--no-sandbox'],
    env: {
      ...process.env,
      ALFRED_PORTA: String(PORTA),
      ALFRED_SERVIDOR: process.execPath,
      ALFRED_SERVIDOR_ARGS: JSON.stringify([path.join(__dirname, 'servidor-falso.js')]),
    },
  });
  try {
    const janela = await app.firstWindow();
    await janela.waitForLoadState('domcontentloaded');
    assert.equal(await janela.title(), 'Alfred');
    assert.equal(await janela.locator('h1').innerText(), 'Alfred de teste');
    assert.equal(await get('/health'), 200, '/health responde');

    // O X esconde: a janela continua existindo, mas invisível, e o servidor segue no ar.
    await app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].close());
    const visivel = await app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].isVisible());
    assert.equal(visivel, false, 'o X esconde a janela');
    assert.equal(await get('/health'), 200, 'servidor segue de pé depois do X');

    // Sem barra de menu/endereço.
    const menu = await app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].isMenuBarVisible());
    assert.equal(menu, false);

    // Sair encerra o app e a porta.
    const fechou = new Promise((r) => app.process().once('exit', r));
    await app.evaluate(({ app: a }) => a.emit('before-quit') || a.quit());
    await Promise.race([fechou, new Promise((r) => setTimeout(r, 10000))]);
    assert.equal(await esperar(async () => (await get('/health')) === null), true, 'a porta fecha ao sair');
    console.log('e2e ok');
  } finally {
    await app.close().catch(() => {});
  }
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
