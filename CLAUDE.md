# Alfred

Assistente pessoal em pt-BR para Windows que resume e-mails, Teams e WhatsApp, cuida da agenda e automatiza tarefas com documentos. Construído sobre o [OpenJarvis](https://github.com/open-jarvis/OpenJarvis) (Apache 2.0), usado como dependência fixada. Projeto solo, repositório **público** `JHerodek/jarbas`.

## Stack

- Python 3.11–3.13 com **uv** (`pyproject.toml` + `uv.lock`). Pacote próprio em `src/alfred/`.
- Base: `openjarvis`, instalado do GitHub em commit fixo (`[tool.uv.sources]`). Estende-se pelos registros dele (`EngineRegistry`, `ConnectorRegistry`, `ChannelRegistry`, `ToolRegistry`, `AgentRegistry`), sem editar o código do OpenJarvis.
- Interface: frontend React + Vite + Tauri copiado do OpenJarvis para `frontend/`, com marca Alfred e textos em pt-BR. Layout de "central de comando" e avatar em malha wireframe que move a boca ao falar: `docs/design/LAYOUT.md`.
- Voz: fala (TTS) e escuta (faster-whisper local) em pt-BR; a amplitude da fala move a boca do avatar.
- Motores: **Gemini** (principal, chave gratuita do Google AI Studio), **Foundry Local** com `qwen3-4b` (offline, API compatível com OpenAI em `localhost`), **Claude** previsto na configuração e desligado.
- Outlook Web e Teams Web: **Playwright** com perfil de navegador próprio. WhatsApp: **Baileys** (bridge Node do OpenJarvis). Documentos: pasta sincronizada do OneDrive.
- Persistência: SQLite local na pasta de dados do usuário, com migrações numeradas e reversíveis.
- Testes: pytest + pytest-cov (mínimo 80% em `src/alfred`) e vitest. Estilo: Ruff. Tipos: mypy.
- Sistema-alvo: **Windows** (macOS e Linux fora do escopo). O Claude Code roda na nuvem (Linux): o que depende do Windows é testado com mocks.

## Comandos

Todos **não verificados**: o código ainda não existe; a tarefa F1-T01 do plano cria o projeto.

| Ação | Comando |
|---|---|
| Instalar | `uv sync` e `npm --prefix frontend ci` |
| Rodar | `uv run alfred` |
| Testar | `uv run pytest` e `npm --prefix frontend test` |
| Lint | `uv run ruff check .` |
| Formatação | `uv run ruff format --check .` |
| Tipos | `uv run mypy src/alfred` |
| Build da interface | `npm --prefix frontend run build` |
| Build desktop (Windows) | `npm --prefix frontend run tauri build` |

## Arquitetura (alvo do plano)

```
src/alfred/
  app.py          # entrada `alfred`: carrega config, registra extensões e sobe servidor + interface
  config.py       # configuração do usuário (motor ativo, pastas, perfis), pasta de dados
  engines/        # Foundry Local, roteador online/offline, presets Gemini/Claude
  browser/        # perfil Playwright persistente, login assistido, helpers de página
  connectors/     # outlook_web, teams_web, onedrive_folder, whatsapp_store
  tools/          # ferramentas do Alfred (lista fechada) e portão de confirmação
  voice/          # fala (TTS) e escuta (STT) em pt-BR
  automations/    # resumos, briefing diário, automações agendadas
  storage/        # SQLite e migrações
frontend/         # interface (cópia rebatizada do OpenJarvis; ver NOTICE); avatar em frontend/src/avatar/
specs/            # specs de features antes do código (`/nova-spec`)
docs/PLANO-DESENVOLVIMENTO.md
docs/design/LAYOUT.md   # referência visual da interface
```

## Regras invioláveis

- Toda dúvida sobre o projeto é feita pela caixa de perguntas (`AskUserQuestion`), com opções e uma recomendada; veja `.claude/rules/asking-questions.md`.
- **Mesmas regras para todos os motores:** Gemini, Foundry Local e o futuro Claude usam a mesma lista de ferramentas e o mesmo portão de confirmação.
- **Ação externa só com confirmação na tela:** enviar e-mail ou WhatsApp, aceitar convite, alterar documento. Ler e resumir é livre. O Alfred nunca envia nada sozinho.
- **Voz nunca vira shell:** texto transcrito vira mensagem de chat comum e só aciona ferramentas da lista fechada, com o mesmo portão de confirmação.
- **Script antes de LLM:** o que é determinístico é código; só vai ao motor o que exige raciocínio (poupa a cota gratuita do Gemini).
- **Não edite o OpenJarvis:** estenda por registro ou subclasse em `src/alfred/`. Se for impossível, pergunte antes.
- **Spec antes do código:** feature nova começa por `/nova-spec`; integração nova segue `/nova-integracao`.
- Segredos (`GEMINI_API_KEY` e outros) só em variável de ambiente ou na tela de configurações (SQLite local). Nunca em código, log, commit, PR ou mensagem ao motor. O repositório é público.
- Mudança de esquema só por migração numerada e reversível no PR.
- Créditos: todo arquivo copiado do OpenJarvis mantém o cabeçalho de licença e é listado em `NOTICE`.

Detalhes: `.claude/rules/code-style.md`, `.claude/rules/testing.md`, `.claude/rules/security.md`.

## Git

- Conventional Commits (`feat(engines): add foundry local engine`), com `Task: <ID>` no rodapé quando vier do plano.
- Branches: `feat/<ID>-<slug>`, `fix/<ID>-<slug>`, `chore/<slug>`.
- PRs com `gh api repos/JHerodek/jarbas/pulls` (na nuvem, `gh pr create` não funciona), **sempre com base na `main`** (`-f base=main`), nunca em outra branch. Nunca merge, force push nem push na `main`.

## Plano de desenvolvimento

O plano está em `docs/PLANO-DESENVOLVIMENTO.md`. Para executar tarefas do plano, use `/executar-plano` (Haiku): ele cumpre uma tarefa por vez, abre um PR por tarefa contra a `main` (a branch sai da tarefa anterior, sem esperar merge) e segue para a próxima, parando só por dúvida ou ao atingir o limite do comando (sem número, até o fim do plano). Depois das tarefas, use `/corrigir-e-revisar` (Sonnet): a fase de correção, em que dois agentes autônomos (`cacador-logica` e `cacador-fluxos`) caçam bugs em paralelo e o ciclo de plano e correção (`docs/PLANO-CORRECAO.md`) repete até os dois não acharem mais nada. Ao final, use `/validar-e-limpar` (Sonnet) para validar a aplicação e limpar o que não é mais usado. Ao concluir qualquer tarefa do plano, marque-a `- [x]`.

Outras skills: `/review`, `/fix-issue`, `/nova-spec`, `/nova-integracao`.
