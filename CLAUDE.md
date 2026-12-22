# Alfred

Assistente pessoal em pt-BR para Windows que resume e-mails, Teams e WhatsApp, cuida da agenda e automatiza tarefas com documentos. Construído sobre o [OpenJarvis](https://github.com/open-jarvis/OpenJarvis) (Apache 2.0), usado como dependência fixada. Projeto solo, repositório **público** `JHerodek/jarbas`.

## Stack

- Python 3.11–3.13 com **uv** (`pyproject.toml` + `uv.lock`). Pacote próprio em `src/alfred/`.
- Base: `openjarvis`, instalado do GitHub em commit fixo (`[tool.uv.sources]`). Estende-se pelos registros dele (`EngineRegistry`, `ConnectorRegistry`, `ChannelRegistry`, `ToolRegistry`, `AgentRegistry`), sem editar o código do OpenJarvis.
- Aplicativo: **Electron** em `desktop/` (janela própria, bandeja, início com o Windows) carrega a interface servida pelo servidor local; substitui a aba do navegador e o Tauri. Spec: `specs/app-desktop/spec.md`.
- Interface: frontend React + Vite + Tauri copiado do OpenJarvis para `frontend/`, com marca Alfred e textos em pt-BR. Layout de "central de comando" e avatar em malha wireframe que move a boca ao falar: `docs/design/LAYOUT.md`.
- Voz: fala (TTS) e escuta (faster-whisper local) em pt-BR; a amplitude da fala move a boca do avatar.
- Motores: **Gemini** (principal, chave gratuita do Google AI Studio), **Foundry Local** com `qwen3-4b` (offline, API compatível com OpenAI em `localhost`), **Claude** previsto na configuração e desligado.
- Outlook Web e Teams Web: **Playwright** com perfil de navegador próprio. WhatsApp: **Baileys** (bridge Node do OpenJarvis). Documentos: pasta sincronizada do OneDrive.
- Persistência: SQLite local na pasta de dados do usuário, com migrações numeradas e reversíveis.
- Testes: pytest + pytest-cov (mínimo 80% em `src/alfred`) e vitest. Estilo: Ruff. Tipos: mypy.
- Sistema-alvo: **Windows** (macOS e Linux fora do escopo). O Claude Code roda na nuvem (Linux): o que depende do Windows é testado com mocks.

## Comandos

Verificados no contêiner (linha de base da FV-T01), exceto o build desktop, que só roda no Windows e não foi verificado. O `npm ci` exige npm 11.19 ou novo (`engine-strict` no `frontend/.npmrc`).

| Ação | Comando |
|---|---|
| Instalar | `uv sync` e `npm --prefix frontend ci` |
| Instalar e rodar no Windows | `scripts\install.ps1` e `scripts\start.ps1` |
| Rodar | `uv run alfred` (abre o navegador; defina `ALFRED_SEM_NAVEGADOR=1` para não abrir) ou `npm --prefix desktop start` (aplicativo) |
| Testar o aplicativo | `npm --prefix desktop test` e `npm --prefix desktop run e2e` |
| Testar | `uv run pytest` e `npm --prefix frontend test` |
| Lint | `uv run ruff check .` |
| Formatação | `uv run ruff format --check .` |
| Tipos | `uv run mypy src/alfred` |
| Build da interface | `npm --prefix frontend run build` |
| Instalador Windows (.exe) | `powershell -File installer\montar.ps1` e depois `iscc /DAppVersion=<versão> installer\alfred.iss` (o CI gera em tag `v*`; o Tauri não é usado) |

## Arquitetura

```
src/alfred/
  app.py          # entrada `alfred`: carrega config, registra extensões e sobe servidor + interface
  extensions.py   # único ponto de registro das extensões do Alfred
  config.py       # configuração do usuário (motor ativo, pastas, perfis), pasta de dados
  configuracoes.py # rotas da tela de configurações (`/alfred/configuracoes*`)
  telemetry.py    # CPU, RAM, tokens por segundo e latência (backend da telemetria)
  engines/        # Foundry Local, roteador online/offline, presets Gemini/Claude, fila offline
  browser/        # perfil Playwright persistente, login assistido, seletores por página
  channels/       # canal WhatsApp (Baileys) e pareamento
  connectors/     # outlook_web, outlook_calendar_web, teams_web, teams_transcripts, onedrive_folder, whatsapp_store
  tools/          # ferramentas do Alfred (lista fechada) e portão de confirmação
  text/           # limpeza de texto e parser de VTT
  voice/          # fala (TTS) e escuta (STT) em pt-BR
  automations/    # resumos, briefing diário, automações agendadas
  storage/        # SQLite e migrações
scripts/          # install.ps1 e start.ps1 (instalação e uso no Windows)
desktop/          # aplicativo Electron (janela, bandeja, servidor escondido)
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
- PRs com `gh api repos/JHerodek/jarbas/pulls` (na nuvem, `gh pr create` não funciona), **sempre com base na `main`** (`-f base=main`), nunca em outra branch.
- Merge: o Claude faz o merge de um PR quando o CI dele está verde, de baixo para cima quando há pilha (decisão do usuário, registrada no plano). Nunca force push nem push direto na `main`.

## Plano de desenvolvimento

O plano está em `docs/PLANO-DESENVOLVIMENTO.md`, em fases e subfases que terminam em produção. A especificação funcional (EF), `docs/ESPECIFICACAO-FUNCIONAL.md`, norteia o desenvolvimento: quando EF e plano divergem, vale a EF, e mudança de requisito passa por `/especificar mudanca`. A ordem dos fluxos é: `/especificar` (Opus) escreve a EF e define as fases; `/executar-plano` (Haiku) cumpre uma tarefa por vez, com um PR por tarefa com base na `main`, e segue sem pedir permissão, parando só por dúvida, bloqueio ou limite; `/corrigir-e-revisar` (auditores Opus, correções Sonnet) repete auditoria e correção até uma rodada sem achados; `/validar-e-limpar` (Sonnet) valida e limpa; `/implantar` (Opus) faz a integração da pilha, gera a versão e leva o instalador a produção. O projeto só está concluído em produção e verificado. Tarefa entregue (verificação passou, PR aberto) fica `- [~]`; vira `- [x]` depois do merge na `main`, registrado pela sincronização (`.claude/rules/plan-status.md`).

Outras skills: `/review`, `/fix-issue`, `/nova-spec`, `/nova-integracao`.
