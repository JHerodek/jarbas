---
paths:
  - "src/**/*.py"
  - "src/**/*.qml"
  - "tests/**/*.py"
---

# Estilo de código

Formatação, ordem de imports e lint são impostos pelo **Ruff** e os tipos pelo **mypy**, configurados em `pyproject.toml`. Não repita aqui o que eles já cobrem: rode `uv run ruff check --fix .`, `uv run ruff format .` e `uv run mypy src` antes de commitar.

## O que as ferramentas não cobrem

- Código, nomes de arquivos e identificadores em inglês; textos da interface, falas do Jarbas e documentação em português do Brasil.
- Toda função pública com anotação de tipo completa. Nada de `Any` sem comentário explicando o motivo.
- **Motores de IA** ficam atrás da interface comum de `src/jarbas/engines/`. Nenhum módulo fora dessa pasta importa `claude_agent_sdk` ou `google.genai` nem fala com o servidor da IA local diretamente.
- **Ferramentas do Jarbas** (ações que um motor pode executar) são registradas uma única vez no registro de ferramentas e servem a todos os motores. Não crie ferramenta só para um motor.
- **Script antes de LLM:** ação determinística (abrir app, relógio, calculadora) é código Python comum; só vai ao motor o que exige raciocínio.

## Interface (PySide6 / Qt)

- A lógica fica em Python; QML só descreve a tela e animações. Nada de regra de negócio em QML.
- A thread da interface nunca bloqueia: chamadas aos motores, voz e disco rodam em `asyncio` integrado ao Qt ou em `QThread`, e falam com a tela por sinais.
- O rosto (esfera de energia) é um componente isolado que só recebe estado (`idle`, `listening`, `thinking`, `speaking`), o volume (fala ou microfone) e o formato de boca do fonema falado. Ele não conhece motores nem voz.
