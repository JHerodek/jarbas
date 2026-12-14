---
paths:
  - "tests/**"
  - "src/**"
  - "frontend/src/**"
---

# Testes

## Ferramentas e metas

- Python: pytest + pytest-cov em `tests/`, espelhando `src/alfred/` (`tests/engines/test_router.py` testa `src/alfred/engines/router.py`).
- Cobertura mínima: **80%** em `src/alfred` (`--cov=src/alfred --cov-fail-under=80`). O OpenJarvis não entra na conta.
- Frontend: vitest (`npm --prefix frontend test`) para componentes e textos.

## O que o ambiente permite

O Claude Code roda na nuvem, em Linux, sem o Outlook, o Teams ou o WhatsApp logados. Por isso:

- Conectores Playwright são testados contra **HTML salvo** em `tests/fixtures/pages/` (páginas sintéticas que imitam a estrutura, sem dados reais), carregado com `page.set_content` ou servidor local.
- Motores são testados com respostas falsas (`respx` ou stub da interface `InferenceEngine`); queda de rede é simulada com exceções do `httpx`.
- Baileys é testado no protocolo JSON-line do bridge, com um processo falso.
- Código só de Windows (caminhos `%APPDATA%`, `foundry service status`) é isolado atrás de uma função pequena, testada com mock.

## Critério de aceite

Toda tarefa do plano termina com um comando que o Haiku consegue rodar no contêiner (um teste nomeado, `uv run pytest tests/...`, lint ou build). Verificação que só roda no Windows vira passo manual descrito no PR, nunca critério de aceite único.
