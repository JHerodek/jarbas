---
paths:
  - "src/**"
  - "tests/**"
  - "frontend/src/**"
---

# Estilo de código

Ruff impõe formatação e lint (config em `pyproject.toml`); mypy confere tipos em `src/alfred`. Não repita aqui o que eles já cobram.

## Idiomas

- Código, identificadores, nomes de arquivo e mensagens de commit: inglês.
- Textos que o usuário vê (interface, respostas, voz, notificações, erros): **pt-BR**, sempre por arquivo de tradução no frontend ou constante em `src/alfred/`, nunca espalhados pelo código.
- Documentação e specs: pt-BR.

## Extensão do OpenJarvis

- Não edite nada do pacote `openjarvis`. Estenda com `@EngineRegistry.register(...)`, `@ConnectorRegistry.register(...)`, `@ChannelRegistry.register(...)`, `ToolRegistry`, `AgentRegistry` ou subclasse, dentro de `src/alfred/`.
- Antes de escrever algo novo, procure no OpenJarvis se já existe (ex.: `engine/openai_compat_engines.py` para motores compatíveis com OpenAI, `channels/whatsapp_baileys.py`, `tools/pdf_tool.py`, `scheduler/`).
- Todo registro do Alfred acontece em um único ponto (`alfred/app.py` ou `alfred/__init__.py`), para ficar fácil saber o que foi estendido.
- Arquivo copiado do OpenJarvis (só o `frontend/`, em princípio) mantém o cabeçalho de licença e entra em `NOTICE`.

## Automação de navegador (Playwright)

- Seletores ficam centralizados por página (`browser/selectors/outlook.py`, `teams.py`), preferindo papel e rótulo acessível (`get_by_role`, `get_by_label`) a classes CSS geradas.
- Toda leitura tem tempo limite explícito e devolve erro tipado (`PageChangedError`, `LoginRequiredError`), nunca trava o app.
- O perfil do navegador fica na pasta de dados do Alfred, nunca no repositório.

## Motores

- Nada de código específico de um motor fora de `engines/`. O resto do app fala com a interface comum do OpenJarvis (`InferenceEngine`).
- O roteador escolhe o motor; ninguém mais decide fallback.
