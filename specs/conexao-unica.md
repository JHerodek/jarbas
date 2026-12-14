# Conexão sempre com o servidor que serviu a tela

- **Tarefa do plano:** FU-T02
- **Status:** implementada

## Objetivo

A tela do Alfred fala só com o servidor que a entregou. Se ele não responde, o usuário vê "O Alfred não está rodando" e um botão "Tentar de novo".

## Fora do escopo

- Acessar o Alfred por outra máquina ou porta.

## Fluxo

1. Ao abrir, a tela apaga o `apiUrl` salvo por versões antigas e remove service workers e caches antigos.
2. Todas as chamadas usam a mesma origem (`getBase()` vazio).
3. Sem resposta de `/health`, o banner aparece; "Tentar de novo" refaz a checagem.

## Reuso do OpenJarvis

`frontend/` copiado; o PWA (`vite-plugin-pwa`) foi retirado do build.

## Dados

- Nada novo. O campo `apiUrl` some das configurações locais. Nada vai ao motor.

## Confirmações na tela

Nenhuma.

## Textos em pt-BR

`navegacao.layout`: "O Alfred não está rodando", "Abra o Alfred pelo atalho e tente de novo.", "Tentar de novo".

## Critérios de aceite

- **CA-1:** `apiUrl` salvo é ignorado (`api.auth.test.ts`, "servidor único").
- **CA-2:** `limparApiUrlAntigo` remove só o `apiUrl`.
- **CA-3:** banner e botão (`BannerSemServidor.test.tsx`).
- **CA-4:** o build não gera service worker nem manifesto.

## Riscos

- Apontar para outro servidor deixa de ser possível (decisão do plano).
