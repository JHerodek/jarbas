# Alfred

Assistente pessoal em português (pt-BR) para Windows. Resume e-mails, chats do Teams e mensagens do WhatsApp, cuida da agenda e automatiza tarefas com documentos da pasta do OneDrive.

O Alfred é construído sobre o [OpenJarvis](https://github.com/open-jarvis/OpenJarvis) (Apache 2.0), usado como dependência fixada em commit. Veja `NOTICE`.

## Status

Em desenvolvimento. Hoje o comando `alfred` ainda só mostra uma mensagem de construção; a inicialização completa chega na tarefa F1-T06 de `docs/PLANO-DESENVOLVIMENTO.md`.

## Desenvolvimento

Requisitos: Python 3.11 a 3.13 e [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run alfred
uv run pytest
uv run ruff check .
uv run mypy src/alfred
```

## Licença

Apache 2.0. Veja `LICENSE` e `NOTICE`.

## Requisitos no Windows

- **Node.js (LTS)**: necessário para o canal do WhatsApp (bridge Baileys). Instale sem permissão de administrador com `winget install OpenJS.NodeJS.LTS`. O aviso de risco de banimento aparece na tela de pareamento.
