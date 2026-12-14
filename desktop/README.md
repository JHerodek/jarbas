# Aplicativo desktop do Alfred (Electron)

Janela própria (sem barra de endereço), ícone na bandeja (Abrir, Ver o registro, Iniciar com o Windows, Sair),
o X esconde na bandeja e o início com o Windows sobe direto na bandeja (`--minimizado`).
Sobe o servidor (`.venv\Scripts\alfred.exe`) escondido e carrega `http://127.0.0.1:8765/`.

- Testes: `npm --prefix desktop test` (funções puras, `node --test`).
- E2E (abre a janela de verdade): `npm --prefix desktop run e2e` (no Linux precisa de `xvfb-run`).
- Desenvolvimento: `npm --prefix desktop start` (usa `uv run alfred` fora do Windows).
- Variáveis de teste: `ALFRED_SERVIDOR`, `ALFRED_SERVIDOR_ARGS`, `ALFRED_PORTA`, `ALFRED_RAIZ`.
