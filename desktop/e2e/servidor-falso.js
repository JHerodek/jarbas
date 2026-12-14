'use strict';
// Servidor falso do Alfred para o teste e2e: /health e uma página simples.
const http = require('node:http');
const porta = Number(process.env.ALFRED_PORTA || 8765);
http
  .createServer((req, res) => {
    if (req.url === '/health') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end('{"status":"ok"}');
      return;
    }
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end('<!doctype html><title>Alfred</title><h1>Alfred de teste</h1><a id="ext" href="https://example.com/" target="_blank">fora</a>');
  })
  .listen(porta, '127.0.0.1');
