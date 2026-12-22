# Plano de desenvolvimento do Alfred

**Estado do plano:** Aprovado (22/12/2026), com a EF ainda por escrever: a EF será produzida pelo `/especificar` antes de novas funcionalidades. Ver a decisão em "Decisões tomadas".

Executado tarefa a tarefa por `/executar-plano` (Haiku), revisado por `/corrigir-e-revisar` (Sonnet, fase de correção), fechado por `/validar-e-limpar` (Sonnet) e levado a produção por `/implantar` (Opus). Cada tarefa é autocontida: diz o que fazer, onde mexer e como provar que terminou.

Estados das tarefas: `- [ ]` pendente, `- [~]` entregue (PR aberto), `- [x]` concluída (PR mergeado na `main`). Regras em `.claude/rules/plan-status.md`.

## 1. Objetivo e escopo

**Objetivo:** o Alfred, assistente pessoal em pt-BR para Windows, construído sobre o OpenJarvis, que:

- resume e-mails e mostra a agenda do Outlook (novo Outlook, lido pelo Outlook Web);
- resume chats do Teams e reuniões que tenham transcrição (sem transcrição, a reunião fica sem resumo);
- resume conversas do WhatsApp (Baileys);
- lê e resume documentos da pasta sincronizada do OneDrive e automatiza tarefas com eles;
- roda automações recorrentes (por exemplo, um briefing diário);
- usa o Gemini online e cai para o Foundry Local quando a rede cai, com o Claude previsto para o futuro;
- abre o Claude no navegador para vibecoding;
- tem a interface de "central de comando" de `docs/design/LAYOUT.md`, com avatar em malha wireframe que move a boca ao falar, voz em pt-BR e telemetria.

**Dentro:** tudo acima, com interface rebatizada (Alfred, avatar novo, pt-BR). Comandos de voz só acionam ferramentas da lista fechada, com o mesmo portão de confirmação.

**Fora:**
- macOS e Linux.
- Envio sem confirmação: o Alfred nunca envia e-mail ou WhatsApp sozinho.
- Microsoft Graph e automação COM do Outlook: indisponíveis.
- Vibecoding integrado: o Claude fica no navegador.
- Logo de morcego do mockup (lembra marca registrada): o Alfred usa logo próprio.

## 2. Premissas e restrições

- **Equipe:** solo. **Prazo:** sem prazo fixo.
- **Máquina-alvo:** Windows, i5-1145G7, 16 GB de RAM, Iris Xe sem GPU dedicada e sem NPU. O motor local precisa ser pequeno e roda na CPU.
- **Rede corporativa:** sem acesso ao Microsoft Graph. O Ollama foi bloqueado na máquina, então o motor local é o **Foundry Local**.
- **Desenvolvimento:** Claude Code na nuvem (Linux). O que depende do Windows (Outlook Web logado, Teams, WhatsApp, Foundry) é testado com fixtures e mocks e validado à mão pelo usuário no Windows.
- **Motor:** chave gratuita do Gemini. Não há acesso à API do Claude agora, mas a estrutura fica pronta para trocar.
- **Base:** OpenJarvis, Apache 2.0, como dependência git fixada no commit `049fae8e3cdbf4951e3516c20063d66ea40f1d6b` (14/12/2026). A extensão Rust dele é opcional (há fallback em Python).

## 3. Arquitetura e decisões técnicas

```mermaid
flowchart LR
  UI[Interface Alfred<br/>frontend React/Tauri] -->|HTTP 127.0.0.1| SRV[Servidor OpenJarvis<br/>+ extensões Alfred]
  SRV --> R{Roteador<br/>online/offline}
  R -->|online| G[Gemini]
  R -->|offline ou erro de rede| F[Foundry Local<br/>qwen3-4b em localhost]
  R -.->|futuro| C[Claude]
  SRV --> T[Ferramentas Alfred<br/>+ portão de confirmação]
  T --> OW[Outlook Web<br/>Playwright]
  T --> TW[Teams Web<br/>Playwright]
  T --> WA[WhatsApp<br/>Baileys]
  T --> OD[Pasta OneDrive]
  SRV --> DB[(SQLite<br/>%APPDATA%\Alfred)]
  SRV --> SCH[Agendador<br/>automações]
```

**Decisões tomadas na configuração (14/12/2026):**

| Decisão | Escolha |
|---|---|
| Base | OpenJarvis como dependência fixada; o Alfred só estende pelos registros |
| Interface | Frontend React + Vite + Tauri copiado do OpenJarvis, com marca, avatar e pt-BR do Alfred |
| Motor principal | Gemini (chave gratuita) |
| Motor offline | Foundry Local com `qwen3-4b` (o Ollama foi bloqueado na máquina) |
| Claude | Previsto na configuração, desligado |
| Outlook (e-mail e agenda) | Outlook Web via Playwright, com perfil próprio |
| Teams (chats e transcrições) | Teams Web via Playwright, com o mesmo perfil |
| WhatsApp | Baileys, com o risco de banimento aceito |
| Documentos | Pasta sincronizada do OneDrive |
| Deploy | Manual |
| Layout | Central de comando de `docs/design/LAYOUT.md` (mockup do usuário) |
| Avatar | Cabeça humana em malha wireframe low-poly que move a boca ao falar |
| Voz | Fala e escuta em pt-BR entram no escopo (avatar falante e botão de microfone do mockup) |

**Decisões em aberto** (quem decide: o usuário, pela caixa de perguntas, quando a tarefa chegar):
- Motor de fala (voz online ou offline): F6-T06.
- Como instalar o Foundry Local sem permissão de administrador: F2-T02.
- Se o build desktop com Tauri é viável na máquina corporativa (Rust e Visual Studio Build Tools): F6-T05.

## 4. Fases e marcos

| Fase | Objetivo | Entregável | Critério de aceite da fase |
|---|---|---|---|
| F1 Fundação | Projeto Alfred rodando de ponta a ponta | `uv run alfred` sobe o servidor e a central de comando do Alfred em pt-BR, com o avatar; chat com o Gemini | Testes, lint e build da interface passam |
| F2 Motores | Gemini, Foundry e troca automática | Roteador online/offline, fila offline, Claude previsto, portão de confirmação | Testes do roteador simulando queda de rede passam |
| F3 Outlook | E-mail e agenda | Leitura do Outlook Web, resumo de e-mails e da agenda, rascunho de resposta com confirmação | Testes com fixtures de página passam |
| F4 Teams | Chats e reuniões | Leitura de chats, download de transcrição e resumo de reunião | Testes com fixtures de página passam |
| F5 WhatsApp e documentos | Mensagens e arquivos | Canal Baileys, resumo do WhatsApp, leitura, resumo e edição de documentos do OneDrive | Testes com bridge falso e arquivos de exemplo passam |
| F6 Automações, voz e telemetria | Uso diário | Automações agendadas, briefing diário, atalho do Claude, configurações, pacote para Windows, fala com boca sincronizada, escuta e telemetria | Testes do agendador passam; build da interface passa |
| FC Correção | Código sem bugs conhecidos | Rodadas de caça a bugs e correção até dois agentes independentes não acharem nada | Última rodada com os dois agentes sem achados; registro em `docs/PLANO-CORRECAO.md` |
| FV Validação e limpeza | Projeto limpo e validado | PR de limpeza com inventário | Tudo que passava na linha de base continua passando |
| F7 Ligar tudo e gerar a aplicação | O app usa o que já existe e é instalado por um `.exe` | Dependências completas, chat com ferramentas e confirmação, resumos, WhatsApp, briefing agendado, voz, telemetria, fila offline, CI no Windows e instalador | CA-1 a CA-17 de `specs/ligar-tudo/spec.md` passam; CI no Windows verde; instalador gerado |

Estimativas: [PREENCHER] (sem prazo definido).

## 5. Backlog por fase

Comandos de verificação comuns a todas as tarefas (passo 5 de `/executar-plano`): `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src/alfred`, `uv run pytest`.

### F1: Fundação

- [x] **F1-T01** Criar o projeto Python do Alfred · P0 · estimativa [PREENCHER] · depende de: nenhuma
  - Criar `pyproject.toml` (pacote `alfred`, Python `>=3.11,<3.14`, script `alfred = "alfred.app:main"`), com `openjarvis` em `[tool.uv.sources]` apontando para `https://github.com/open-jarvis/OpenJarvis` no `rev = "049fae8e3cdbf4951e3516c20063d66ea40f1d6b"`. Dependências de desenvolvimento: pytest, pytest-cov, pytest-asyncio, respx, ruff, mypy. Configurar ruff, mypy (`src/alfred`) e pytest (`--cov=src/alfred --cov-fail-under=80`). Criar `README.md` curto em pt-BR, `LICENSE` Apache 2.0 e `NOTICE` com os créditos ao OpenJarvis (autores e link, como no NOTICE dele).
  - Arquivos: `pyproject.toml`, `uv.lock`, `src/alfred/__init__.py`, `src/alfred/app.py` (stub `main()`), `tests/test_package.py`, `README.md`, `LICENSE`, `NOTICE`.
  - Aceite: `uv sync` termina sem erro; `uv run python -c "import alfred, openjarvis"` roda; `uv run pytest tests/test_package.py` passa; ruff e mypy passam.

- [x] **F1-T02** Configuração e pasta de dados · P0 · depende de: F1-T01
  - `alfred/config.py`: pasta de dados `%APPDATA%\Alfred` no Windows (em outros sistemas, `platformdirs` para os testes), com subpastas `browser-profile/`, `whatsapp-auth/` e `logs/`. Configuração do usuário (motor ativo, modelo de cada motor, pasta do OneDrive, integrações ligadas ou desligadas, todas **desligadas** por padrão). A chave do Gemini vem de `GEMINI_API_KEY` ou da tabela `settings`, nunca de arquivo versionado.
  - Arquivos: `src/alfred/config.py`, `tests/test_config.py`.
  - Aceite: `uv run pytest tests/test_config.py` passa, cobrindo o caminho no Windows (mockado), os padrões desligados e a chave lida do ambiente.

- [x] **F1-T03** SQLite com migrações reversíveis · P0 · depende de: F1-T02
  - `alfred/storage/`: banco `alfred.sqlite` na pasta de dados; executor de migrações numeradas (`0001_settings.py` com `up` e `down`); tabela `settings` (chave e valor) e `schema_version`. Banco separado do OpenJarvis.
  - Arquivos: `src/alfred/storage/{__init__,db,migrate}.py`, `src/alfred/storage/migrations/0001_settings.py`, `tests/storage/test_migrate.py`.
  - Aceite: `uv run pytest tests/storage` passa, cobrindo `up` e `down` em banco temporário e a idempotência.

- [x] **F1-T04** Copiar o frontend do OpenJarvis · P0 · depende de: F1-T01
  - Copiar `frontend/` do OpenJarvis (no mesmo commit fixado) para `frontend/`, mantendo os cabeçalhos de licença; registrar a cópia em `NOTICE` (origem, commit e o que foi alterado). Ainda sem mudar marca nem textos.
  - Arquivos: `frontend/**`, `NOTICE`.
  - Aceite: `npm --prefix frontend ci` e `npm --prefix frontend run build` passam; `npm --prefix frontend test` passa.

- [x] **F1-T05** Rebatizar para Alfred, pt-BR e tema · P0 · depende de: F1-T04
  - Trocar nome, título da janela e ícones para **Alfred**, com logo próprio (sem morcego); extrair os textos visíveis para arquivos de tradução e traduzir para pt-BR; aplicar o tema de `docs/design/LAYOUT.md` (cores, tipografia, painéis).
  - Arquivos: `frontend/src/**`, `frontend/public/**`, `frontend/src-tauri/tauri.conf.json`, `frontend/src/i18n/pt-BR.*`.
  - Aceite: `npm --prefix frontend test` e `npm --prefix frontend run build` passam; `grep -rniE "openjarvis|jarvis" frontend/src frontend/public` não acha texto visível ao usuário (créditos em "Sobre" são exceção e ficam listados no PR). Revisar com o `ptbr-reviewer`.

- [x] **F1-T06** Entrada `alfred` de ponta a ponta com o Gemini · P0 · depende de: F1-T02, F1-T05
  - `alfred/app.py`: carrega a configuração, registra as extensões do Alfred num ponto único, sobe o servidor do OpenJarvis em `127.0.0.1` com o motor de nuvem e um modelo Gemini (padrão `gemini-2.5-flash`), serve a interface do Alfred e abre o navegador. Mensagem clara em pt-BR se faltar a `GEMINI_API_KEY`.
  - Arquivos: `src/alfred/app.py`, `src/alfred/extensions.py`, `tests/smoke/test_app_starts.py`.
  - Aceite: `uv run pytest tests/smoke` passa, com motor falso, servidor subindo em `127.0.0.1` e rota de chat respondendo. Passo manual no Windows, descrito no PR: `uv run alfred` com a chave e uma pergunta em pt-BR.

- [x] **F1-T07** Layout da central de comando · P0 · depende de: F1-T05
  - Montar a estrutura de `docs/design/LAYOUT.md`: cabeçalho, menu lateral (Chat, Agentes, Memória, Ferramentas, Telemetria, Configurações), chat, painel do avatar (por enquanto um espaço reservado) e coluna de telemetria com cartões de dados simulados. As telas que já existem no frontend do OpenJarvis são reaproveitadas dentro dos itens do menu. Em telas estreitas, telemetria e avatar recolhem.
  - Arquivos: `frontend/src/layout/**`, `frontend/src/components/**`.
  - Aceite: `npm --prefix frontend test` passa, com teste que renderiza o layout e encontra os cinco itens do menu e os quatro cartões de telemetria; `npm --prefix frontend run build` passa.

- [x] **F1-T08** Avatar em malha wireframe · P0 · depende de: F1-T07
  - Componente `NeuralAvatar`: cabeça humana low-poly desenhada com vértices e arestas (WebGL via three.js ou Canvas 2D; escolha a mais leve e registre no PR), ciano com vértices âmbar e anéis de HUD. Estados `repouso`, `ouvindo`, `pensando` e `falando`; propriedade `mouthOpen` (0 a 1) que abre e fecha a boca deslocando os vértices da região da boca. Sem GPU dedicada: até 30 FPS, pausar animação quando o painel estiver oculto e respeitar `prefers-reduced-motion`.
  - Arquivos: `frontend/src/avatar/**`, `frontend/package.json` (se usar three.js).
  - Aceite: `npm --prefix frontend test` passa, cobrindo a troca de estados e o fato de `mouthOpen` alterar a geometria da boca; `npm --prefix frontend run build` passa.

### F2: Motores e roteador online/offline

- [x] **F2-T01** Presets de motor (Gemini ativo, Claude desligado) · P0 · depende de: F1-T06
  - `alfred/engines/presets.py`: perfis `gemini` (ativo) e `claude` (desligado, modelo [PREENCHER] quando liberado, lendo `ANTHROPIC_API_KEY`). Trocar de motor é só mudar a configuração, e nenhum código fora de `engines/` cita um motor específico.
  - Arquivos: `src/alfred/engines/{__init__,presets}.py`, `tests/engines/test_presets.py`.
  - Aceite: `uv run pytest tests/engines/test_presets.py` passa, incluindo um teste que troca o preset para `claude` e verifica que o motor de nuvem do OpenJarvis é chamado com um modelo Anthropic (com cliente falso).

- [x] **F2-T02** Motor Foundry Local · P0 · depende de: F1-T06
  - Registrar o motor `foundry` no `EngineRegistry` com a mesma base de `openjarvis/engine/openai_compat_engines.py`. Descobrir o endereço rodando `foundry service status` com argumentos fixos (a porta muda) e aceitar só `localhost`/`127.0.0.1`. Modelo padrão `qwen3-4b` (confirmar o apelido no catálogo do Foundry e registrar no PR).
  - **Pergunta pronta:** "F2-T02: como o Foundry Local será instalado na máquina corporativa?" Opções:
    - "winget sem administrador (Recomendado)": `winget install Microsoft.FoundryLocal` no escopo do usuário, se a política permitir.
    - "Pedir à TI": a TI instala, o que pode demorar.
    - "Ficar sem modo offline por ora": o roteador só avisa "sem conexão".
  - Arquivos: `src/alfred/engines/foundry.py`, `tests/engines/test_foundry.py`.
  - Aceite: `uv run pytest tests/engines/test_foundry.py` passa, cobrindo a descoberta com saída de CLI simulada, a rejeição de endereço remoto e a geração com servidor falso (`respx`).

- [x] **F2-T03** Roteador online/offline · P0 · depende de: F2-T01, F2-T02
  - `alfred/engines/router.py`: tenta o motor de nuvem ativo; em erro de rede, tempo esgotado, cota estourada (HTTP 429) ou sem conexão, refaz o pedido no Foundry, trocando também o nome do modelo. Expõe qual motor respondeu. Verifica a conectividade antes, com cache curto, para não esperar o tempo limite a cada pedido.
  - Arquivos: `src/alfred/engines/router.py`, `tests/engines/test_router.py`.
  - Aceite: `uv run pytest tests/engines/test_router.py` passa, cobrindo nuvem ok, queda de rede, 429, nuvem e local ambos fora (erro claro em pt-BR) e volta da rede.

- [x] **F2-T04** Indicador do motor ativo na interface · P1 · depende de: F2-T03, F1-T07 · entregue em parte: chip do cabeçalho e `/alfred/motor`. O rótulo por resposta foi para **F2-T04b**.
  - Mostrar no chip do cabeçalho (`docs/design/LAYOUT.md`), com latência, e em cada resposta qual motor respondeu ("Gemini (online)" ou "Local (offline)"), com aviso de que o Gemini gratuito pode usar os dados (`.claude/rules/security.md`).
  - **Estado:** chip no cabeçalho com latência e endpoint `/alfred/motor` feitos (roteador ligado ao `app.py`). **Pendente:** o rótulo em cada resposta, que depende de o OpenJarvis repassar o campo `motor` na resposta de chat. Tarefa mantida em aberto até isso.
  - Arquivos: `frontend/src/**`, rota ou evento do servidor em `src/alfred/`.
  - Aceite: `npm --prefix frontend test` passa, com teste do componente do indicador; `uv run pytest` passa.

- [x] **F2-T04b** Rótulo do motor em cada resposta · P1 · depende de: F2-T04, F7-T02 · Desbloqueada pela F7: o `/alfred/chat` devolve o campo `motor` em cada resposta, sem depender do OpenJarvis. · Feito: cada resposta do chat do Alfred mostra "Gemini (online)" ou "Local (offline)"; respostas da nuvem trazem o aviso de que o Gemini gratuito pode usar os dados, sempre visível sob o rodapé (`lib/rotulo-motor.ts`, `XRayFooter`).
  - Em cada resposta, qual motor respondeu ("Gemini (online)" ou "Local (offline)"), com aviso de que o Gemini gratuito pode usar os dados (`.claude/rules/security.md`).
  - Arquivos: `frontend/src/**`, rota ou evento do servidor em `src/alfred/`.
  - Aceite: `npm --prefix frontend test` passa, com teste do rótulo; `uv run pytest` passa.

- [x] **F2-T05** Fila de tarefas offline · P1 · depende de: F2-T03, F1-T03
  - Pedidos que exigem rede (ler o Outlook, o Teams ou o WhatsApp) feitos offline entram numa fila no SQLite (migração `0002_offline_queue`) e rodam quando a rede volta, com aviso ao usuário.
  - Arquivos: `src/alfred/engines/offline_queue.py`, `src/alfred/storage/migrations/0002_offline_queue.py`, `tests/engines/test_offline_queue.py`.
  - Aceite: `uv run pytest tests/engines/test_offline_queue.py tests/storage` passa.

- [x] **F2-T06** Ferramentas do Alfred e portão de confirmação · P0 · depende de: F1-T06
  - `alfred/tools/registry.py`: lista fechada das ferramentas do Alfred, marcadas como `read` ou `external`. `alfred/tools/confirm.py`: toda ferramenta `external` pausa e pede confirmação na interface, com o texto exato do que será feito; vale para qualquer motor.
  - Arquivos: `src/alfred/tools/{__init__,registry,confirm}.py`, `tests/tools/test_confirm.py`.
  - Aceite: `uv run pytest tests/tools` passa, cobrindo ferramenta `external` bloqueada sem confirmação, liberada com confirmação, recusada, e o mesmo comportamento com dois motores falsos. Revisar com o `security-auditor`.

### F3: Outlook (e-mail e agenda)

- [x] **F3-T01** Perfil de navegador e login assistido · P0 · depende de: F1-T02
  - `alfred/browser/profile.py`: contexto persistente do Playwright na pasta `browser-profile/` dos dados do Alfred. Comando "Entrar no Microsoft 365" abre o navegador visível para o usuário logar uma vez; depois roda em segundo plano. Detecta sessão expirada (`LoginRequiredError`) e pede novo login em pt-BR. Centralizar seletores em `browser/selectors/`.
  - Arquivos: `src/alfred/browser/{__init__,profile,errors}.py`, `tests/browser/test_profile.py`.
  - Aceite: `uv run pytest tests/browser/test_profile.py` passa, com Chromium em modo headless e páginas locais simulando "logado" e "login necessário".

- [x] **F3-T02** Conector Outlook Web: e-mails · P0 · depende de: F3-T01
  - Registrar o conector `outlook_web` no `ConnectorRegistry`: lista e-mails da Caixa de Entrada (remetente, assunto, data, prévia, lido ou não) e abre o corpo de um e-mail, em outlook.office.com. Somente leitura. Seletores por papel ou rótulo.
  - Arquivos: `src/alfred/connectors/outlook_web.py`, `src/alfred/browser/selectors/outlook.py`, `tests/connectors/test_outlook_web.py`, `tests/fixtures/pages/outlook_inbox.html`, `tests/fixtures/pages/outlook_message.html` (sintéticos).
  - Aceite: `uv run pytest tests/connectors/test_outlook_web.py` passa com as fixtures; mudança de estrutura gera `PageChangedError`, sem travar. Passo manual no Windows descrito no PR.

- [x] **F3-T03** Conector Outlook Web: agenda · P0 · depende de: F3-T01
  - Ler os eventos de hoje e dos próximos 7 dias (título, horário, local ou link, organizador) na visão de calendário do Outlook Web. Somente leitura.
  - Arquivos: `src/alfred/connectors/outlook_calendar_web.py`, `src/alfred/browser/selectors/outlook.py`, `tests/connectors/test_outlook_calendar_web.py`, `tests/fixtures/pages/outlook_calendar.html`.
  - Aceite: `uv run pytest tests/connectors/test_outlook_calendar_web.py` passa.

- [x] **F3-T04** Resumo de e-mails e da agenda · P0 · depende de: F3-T02, F3-T03, F2-T03
  - Ferramentas `read` "resumir e-mails" e "agenda do dia". Por código: filtrar o período, agrupar por remetente ou conversa e retirar assinaturas e históricos citados. Ao motor, mandar só o necessário. Resposta em pt-BR com destaques (ação pedida, prazo).
  - Arquivos: `src/alfred/automations/email_summary.py`, `src/alfred/automations/agenda.py`, `src/alfred/text/cleanup.py`, `tests/automations/test_email_summary.py`, `tests/automations/test_agenda.py`.
  - Aceite: `uv run pytest tests/automations` passa, conferindo com motor falso o prompt montado (sem assinaturas nem endereços completos). Revisar com o `privacy-auditor`.

- [x] **F3-T05** Rascunho e envio de resposta com confirmação · P2 · depende de: F3-T02, F2-T06
  - Ferramenta `external` "responder e-mail": o motor redige, o usuário vê o texto e o destinatário e confirma; só então o Playwright envia pelo Outlook Web. Sem confirmação, nada é enviado.
  - Arquivos: `src/alfred/connectors/outlook_web.py`, `src/alfred/tools/email_reply.py`, `tests/tools/test_email_reply.py`.
  - Aceite: `uv run pytest tests/tools/test_email_reply.py` passa, cobrindo "sem confirmação não envia". Revisar com o `security-auditor`.

### F4: Teams (chats e reuniões)

- [x] **F4-T01** Conector Teams Web: chats · P0 · depende de: F3-T01
  - Registrar o conector `teams_web`: lista os chats com mensagens novas e lê as mensagens recentes de um chat (autor, hora, texto) em teams.microsoft.com, com o mesmo perfil de navegador. Somente leitura.
  - Arquivos: `src/alfred/connectors/teams_web.py`, `src/alfred/browser/selectors/teams.py`, `tests/connectors/test_teams_web.py`, `tests/fixtures/pages/teams_chats.html`, `tests/fixtures/pages/teams_chat_thread.html`.
  - Aceite: `uv run pytest tests/connectors/test_teams_web.py` passa.

- [x] **F4-T02** Transcrições de reunião do Teams · P0 · depende de: F4-T01, F3-T03
  - Para reuniões já encerradas da agenda, abrir o resumo da reunião (recap) no Teams Web e baixar a transcrição (.vtt ou .docx) para a pasta de dados. Sem transcrição, marcar "sem transcrição" e seguir sem erro.
  - Arquivos: `src/alfred/connectors/teams_transcripts.py`, `src/alfred/text/vtt.py`, `tests/connectors/test_teams_transcripts.py`, `tests/fixtures/transcripts/sample.vtt`.
  - Aceite: `uv run pytest tests/connectors/test_teams_transcripts.py` passa, cobrindo o parser de VTT, o caso "sem transcrição" e o download simulado.

- [x] **F4-T03** Resumo de reunião · P0 · depende de: F4-T02, F2-T03
  - Resumir a transcrição em pt-BR: decisões, tarefas com responsável e prazo, e pendências. Transcrições longas são divididas em partes por código e resumidas em etapas (cabem na cota e no contexto). Guardar o resumo no SQLite (migração `0003_meeting_summaries`).
  - Arquivos: `src/alfred/automations/meeting_summary.py`, `src/alfred/storage/migrations/0003_meeting_summaries.py`, `tests/automations/test_meeting_summary.py`.
  - Aceite: `uv run pytest tests/automations/test_meeting_summary.py tests/storage` passa. Revisar com o `privacy-auditor`.

- [x] **F4-T04** Resumo dos chats do Teams · P1 · depende de: F4-T01, F2-T03
  - Ferramenta `read` "resumir Teams": por chat, o que mudou desde o último resumo, com menções ao usuário em destaque. O controle do "último resumo" fica no SQLite.
  - Arquivos: `src/alfred/automations/teams_summary.py`, `tests/automations/test_teams_summary.py`.
  - Aceite: `uv run pytest tests/automations/test_teams_summary.py` passa.

### F5: WhatsApp e documentos

- [x] **F5-T01** Canal WhatsApp via Baileys · P0 · depende de: F1-T06, F2-T06
  - Ativar o canal `whatsapp_baileys` do OpenJarvis com a autenticação em `whatsapp-auth/` dos dados do Alfred; mostrar o QR code de pareamento na interface, em pt-BR, com aviso do risco de banimento. Envio só pelo portão de confirmação. Requer Node.js no Windows (registrar no README).
  - Arquivos: `src/alfred/channels/whatsapp.py`, `frontend/src/**` (tela de pareamento), `tests/channels/test_whatsapp.py`.
  - Aceite: `uv run pytest tests/channels/test_whatsapp.py` passa com processo de bridge falso (protocolo JSON-line), cobrindo QR, mensagem recebida e envio bloqueado sem confirmação.

- [x] **F5-T02** Armazenar e resumir mensagens do WhatsApp · P1 · depende de: F5-T01, F2-T03
  - Guardar as mensagens recebidas no SQLite (migração `0005_whatsapp_messages`), com retenção configurável (padrão de 30 dias). Ferramenta `read` "resumir WhatsApp" por conversa, desde o último resumo.
  - Arquivos: `src/alfred/connectors/whatsapp_store.py`, `src/alfred/automations/whatsapp_summary.py`, `src/alfred/storage/migrations/0005_whatsapp_messages.py`, `tests/automations/test_whatsapp_summary.py`.
  - Aceite: `uv run pytest tests/automations/test_whatsapp_summary.py tests/storage` passa, incluindo a retenção. Revisar com o `privacy-auditor`.

- [x] **F5-T03** Conector da pasta do OneDrive · P0 · depende de: F1-T02
  - Registrar o conector `onedrive_folder`: lista e lê arquivos `.docx`, `.xlsx`, `.pptx`, `.pdf`, `.txt` e `.md` só dentro da pasta configurada (recusa caminho fora dela, inclusive por `..` ou link). Reaproveitar os leitores do OpenJarvis (por exemplo, `tools/pdf_tool.py`) quando existirem.
  - Arquivos: `src/alfred/connectors/onedrive_folder.py`, `tests/connectors/test_onedrive_folder.py`, `tests/fixtures/docs/` (arquivos sintéticos).
  - Aceite: `uv run pytest tests/connectors/test_onedrive_folder.py` passa, cobrindo a leitura de cada formato e a recusa fora da pasta.

- [x] **F5-T04** Leitura e resumo de documentos · P0 · depende de: F5-T03, F2-T03
  - Ferramenta `read` "resumir documento" e "perguntar ao documento"; documentos longos são divididos por código.
  - Arquivos: `src/alfred/automations/document_summary.py`, `tests/automations/test_document_summary.py`.
  - Aceite: `uv run pytest tests/automations/test_document_summary.py` passa.

- [x] **F5-T05** Tarefas com documentos (criar e editar) · P1 · depende de: F5-T04, F2-T06 · Feito nesta tarefa: criar relatório a partir de modelo (escolha do usuário). Ficam para tarefa seguinte: preencher planilha .xlsx e acrescentar seção (a cópia de segurança já existe, `copia_de_seguranca`, para elas).
  - Ferramentas `external`: criar documento a partir de modelo, preencher planilha e acrescentar seção. Sempre com prévia e confirmação; guardam uma cópia da versão anterior na pasta de dados antes de alterar.
  - **Pergunta pronta:** "F5-T05: quais tarefas com documentos entram primeiro?" Opções:
    - "Relatório a partir de modelo .docx (Recomendado)": cobre o caso de relatórios recorrentes.
    - "Atualizar planilha .xlsx": preenche linhas a partir de e-mails ou reuniões.
    - "Ata de reunião": gera .docx a partir do resumo da F4-T03.
  - Arquivos: `src/alfred/tools/documents.py`, `tests/tools/test_documents.py`.
  - Aceite: `uv run pytest tests/tools/test_documents.py` passa, cobrindo prévia, confirmação, cópia de segurança e recusa fora da pasta.

### F6: Automações e uso diário

- [x] **F6-T01** Automações agendadas · P0 · depende de: F2-T06, F1-T03 · Feito: backend (agendador próprio com relógio injetado, migração `0006_automations`, criar, ligar, rodar e falhar isolado). Pendente: tela de criar e editar em pt-BR (`frontend/`) e o agendador ainda não é chamado pelo app. Não usa o agendador do OpenJarvis (escolha do usuário).
  - Agendador próprio do Alfred (não o `openjarvis.scheduler`, por escolha do usuário) para automações recorrentes, guardadas no SQLite (migração `0006_automations`), criadas e editadas pela interface em pt-BR. Automação com ação `external` sempre pede confirmação na hora de agir.
  - Arquivos: `src/alfred/automations/scheduler.py`, `src/alfred/storage/migrations/0006_automations.py`, `frontend/src/**`, `tests/automations/test_scheduler.py`.
  - Aceite: `uv run pytest tests/automations/test_scheduler.py tests/storage` passa, com relógio falso.

- [x] **F6-T02** Briefing diário · P0 · depende de: F6-T01, F3-T04, F4-T03, F4-T04, F5-T02 · Feito: montagem do briefing com fonte que falha (aviso sem conteúdo do erro) e automação padrão desligada. Pendente: ligar cada fonte aos conectores reais no app (depende da fiação de F6-T04 e do laço do agendador).
  - Automação padrão (desligada até o usuário ligar): no horário escolhido, junta agenda do dia, e-mails importantes, Teams, WhatsApp e reuniões de ontem num resumo único em pt-BR na interface. Fonte indisponível (sessão expirada, offline) aparece como aviso, sem derrubar o resto.
  - Arquivos: `src/alfred/automations/daily_briefing.py`, `tests/automations/test_daily_briefing.py`.
  - Aceite: `uv run pytest tests/automations/test_daily_briefing.py` passa, cobrindo uma fonte com falha.

- [x] **F6-T03** Atalho "Abrir Claude" para vibecoding · P2 · depende de: F1-T06 · Feito: ferramenta de leitura que abre https://claude.ai (navegador mockado nos testes). Pendente: botão e comando na interface (`frontend/`) e registro na lista fechada de ferramentas.
  - Botão e comando "abrir Claude" que abrem `https://claude.ai` no navegador padrão. Nada além disso.
  - Arquivos: `src/alfred/tools/open_claude.py`, `frontend/src/**`, `tests/tools/test_open_claude.py`.
  - Aceite: `uv run pytest tests/tools/test_open_claude.py` passa, com o `webbrowser.open` mockado.

- [x] **F6-T04** Tela de configurações em pt-BR · P1 · depende de: F2-T04, F5-T01, F5-T03
  - Uma tela para chave do Gemini (guardada no SQLite e mostrada mascarada), motor ativo, pasta do OneDrive, ligar ou desligar cada integração, login no Microsoft 365 e pareamento do WhatsApp.
  - Arquivos: `frontend/src/**`, rotas em `src/alfred/`, `tests/test_settings_routes.py`.
  - Aceite: `uv run pytest tests/test_settings_routes.py` e `npm --prefix frontend test` passam; a chave nunca volta inteira pela API. Revisar com o `ptbr-reviewer`.
  - Nota: entregue a tela em `/configuracoes-alfred` (rotas `/alfred/configuracoes*`, testes em `tests/test_settings_routes.py`). Login no Microsoft 365 pelo login assistido da F3-T01. Pendentes: link no menu lateral; o motor salvo só passa a valer no código de inicialização (`app.py` ainda usa o padrão), e a chave e o motor precisam de teste manual no Windows.

- [x] **F6-T05** Pacote para Windows · P1 · depende de: F6-T02, F6-T04 · Feito com scripts `.ps1` (escolha do usuário, que voltou da escolha Tauri). O `.exe` Tauri fica fora desta entrega: exigiria reescrever `frontend/src-tauri/src/lib.rs` (cerca de 4.500 linhas) e não dá para verificá-lo neste contêiner.
  - Documentar e preparar a instalação no Windows: script `scripts/install.ps1` (uv, dependências, Playwright Chromium, verificação do Node e do Foundry) e `scripts/start.ps1`.
  - **Pergunta pronta:** "F6-T05: como o Alfred será empacotado na máquina corporativa?" Opções:
    - "Interface no navegador + scripts (Recomendado)": dispensa Rust e Visual Studio Build Tools, que costumam exigir administrador.
    - "App desktop Tauri (.exe)": exige Rust e Build Tools na máquina de build.
  - Arquivos: `scripts/install.ps1`, `scripts/start.ps1`, `README.md`.
  - Aceite: `npm --prefix frontend run build` passa; os scripts passam por análise estática, se disponível no contêiner (`pwsh -NoProfile -Command "Invoke-ScriptAnalyzer ..."`); se não, registrar no PR como verificação manual no Windows.

- [x] **F6-T06** Fala (TTS) em pt-BR com movimento da boca · P1 · depende de: F1-T08, F2-T03 · Feito: backend `TTSSapi` com motor SAPI injetado (texto limpo, desligável, falha sem detalhe interno), e `lipsync` (amplitude → `mouthOpen`, suavizada). Pendente: implementação real do SAPI por `ctypes` na API COM (só verificável no Windows, teste manual) e ligação do lipsync ao `NeuralAvatar` e ao áudio do navegador.
  - O Alfred fala as respostas (desligável). O áudio toca no navegador, e a amplitude, via Web Audio `AnalyserNode`, alimenta o `mouthOpen` do avatar, com o estado `falando` durante a fala. Usar o registro de TTS do OpenJarvis (`TTSRegistry`) quando servir.
  - **Pergunta pronta:** "F6-T06: qual motor de fala o Alfred usa?" Opções:
    - "Voz do Windows (SAPI) pt-BR (Recomendado)": offline e sem custo, funciona com a rede caída; voz menos natural.
    - "Edge TTS online + SAPI offline": voz neural mais natural quando há rede (serviço não oficial da Microsoft), com SAPI como reserva.
    - "Piper local": voz neural offline, mas exige baixar o modelo e pode ser barrado pela política, como o Ollama.
  - Arquivos: `src/alfred/voice/tts.py`, `frontend/src/avatar/lipsync.ts`, `tests/voice/test_tts.py`, `frontend/src/avatar/lipsync.test.ts`.
  - Aceite: `uv run pytest tests/voice/test_tts.py` passa, com motor de fala falso; `npm --prefix frontend test` passa, com teste do lipsync (amplitude simulada move `mouthOpen`).

- [x] **F6-T07** Escuta (microfone) em pt-BR · P1 · depende de: F6-T06, F2-T06
  - Nota: entregue só o backend (`src/alfred/voice/stt.py`, testes com áudio sintético e transcritor falso). Pendente: botão de microfone, Ctrl+Espaço e estado `ouvindo` do avatar em `frontend/`; revisão com `security-auditor`; teste com faster-whisper real no Windows (passo manual).
  - Botão de microfone e atalho Ctrl+Espaço gravam a fala (avatar no estado `ouvindo`); transcrição local com faster-whisper `base` ou `small` em CPU, pelo registro de fala do OpenJarvis (`SpeechRegistry`) quando servir. O texto transcrito vira mensagem de chat comum: **voz nunca vira comando de shell**, e ferramentas `external` continuam pedindo confirmação na tela.
  - Arquivos: `src/alfred/voice/stt.py`, `frontend/src/components/**`, `tests/voice/test_stt.py`.
  - Aceite: `uv run pytest tests/voice/test_stt.py` passa, com áudio sintético e transcritor falso; inclui teste de que o texto transcrito passa pelo mesmo fluxo de chat e de confirmação. Revisar com o `security-auditor`.

- [x] **F6-T08** Telemetria com dados reais · P2 · depende de: F1-T07, F2-T03
  - Nota: entregue só o backend (`src/alfred/telemetry.py`: CPU, RAM, temperatura melhor esforço, tokens por segundo e latência da última resposta, ferramentas em uso). Pendente: rota em `127.0.0.1` ligada ao app e coluna em `frontend/src/components/telemetry/`.
  - Rota de telemetria em `127.0.0.1` com CPU e RAM (psutil), temperatura quando disponível, tokens por segundo e latência até o primeiro token da última resposta, motor ativo e ferramentas em uso; a coluna de telemetria atualiza a cada poucos segundos. Nada de GPU/VRAM, porque a máquina-alvo não tem.
  - Arquivos: `src/alfred/telemetry.py`, `frontend/src/components/telemetry/**`, `tests/test_telemetry.py`.
  - Aceite: `uv run pytest tests/test_telemetry.py` e `npm --prefix frontend test` passam.

### Fase 0: especificação (`executor: especificar`)

Executada por `/especificar` (Opus). Pendente: a EF ainda não foi escrita. Não é pré-requisito para o `/executar-plano`, por decisão registrada (22/12/2026).

- [ ] **F0-1-T01** Levantar o que já se sabe e escrever o rascunho da EF · executor: especificar · depende de: nada
  - Aceite: `docs/ESPECIFICACAO-FUNCIONAL.md` existe no modelo de `.claude/skills/especificar/ef-template.md`, com RF, RN, RNF e critérios Dado/Quando/Então.
- [ ] **F0-1-T02** Resolver as questões em aberto da EF · executor: especificar · depende de: F0-1-T01
  - Aceite: nenhuma `EF-Qnn` aberta que bloqueie o desenvolvimento.
- [ ] **F0-1-T03** Definir fases, subfases e rastreabilidade · executor: especificar · depende de: F0-1-T02
  - Aceite: cada requisito P0 e P1 tem tarefa; cada tarefa aponta para requisito, "fundação" ou "adequação".
- [ ] **F0-1-T04** Auditar a EF e o plano até uma rodada limpa · executor: especificar · depende de: F0-1-T03
  - Aceite: "Auditoria da especificação" registra a última rodada sem achados confirmados.
- [ ] **F0-1-T05** Aprovar a EF e o plano · executor: especificar · depende de: F0-1-T04
  - Aceite: EF com status "Aprovada", versão 1.0 e aprovador no controle de mudanças.

### Fase de correção (FC)

Executada por `/corrigir-e-revisar` (Sonnet), depois de F1 a F6 e antes da fase final. O plano de cada rodada e o registro ficam em `docs/PLANO-CORRECAO.md`.

- [x] **FC-T01** Caça e correção até a rodada limpa · executor: sonnet · depende de: todas as tarefas F1–F6
  - Em cada rodada, `cacador-logica` e `cacador-fluxos` percorrem o código em paralelo, de forma autônoma e independente; a sessão triagem os achados, monta o plano da rodada (`FC-rN-TNN`), corrige com teste de regressão e abre um PR por rodada. Repete até uma rodada em que os dois respondem `SEM ACHADOS`.
  - Arquivos: `docs/PLANO-CORRECAO.md`, e o que cada correção tocar em `src/alfred/`, `frontend/src/` e `tests/`.
  - Aceite: última rodada registrada como limpa (ambos sem achados); `uv run pytest`, `npm --prefix frontend test`, ruff e mypy passam; nenhuma tarefa `FC-*` aberta além das `BLOQUEADA` listadas no relatório.

### Fase final: validação e limpeza (`executor: sonnet`)

Executada por `/validar-e-limpar`. Todas dependem de todas as tarefas F1 a F6 e da FC-T01.

- [x] **FV-T01** Validação inicial (linha de base) · executor: sonnet · depende de: todas as tarefas F1–F6
  - Aceite: `uv run pytest`, `npm --prefix frontend test`, ruff, mypy, `npm --prefix frontend run build` e `uv run pytest tests/smoke` rodados, com o resultado registrado no PR.
- [x] **FV-T02** Código morto · executor: sonnet · depende de: FV-T01
  - Aceite: inventário no PR; validação igual à linha de base.
- [x] **FV-T03** Documentos obsoletos · executor: sonnet · depende de: FV-T01
  - Aceite: README, specs e este plano batem com o código; validação igual à linha de base.
- [x] **FV-T04** Dados de banco sem uso · executor: sonnet · depende de: FV-T01 · Nada a remover: toda tabela e coluna das migrações 0001 a 0006 tem código que as usa; nenhuma migração nova.
  - Aceite: cada remoção é uma migração numerada com `up` e `down`, testada em `tests/storage`.
- [x] **FV-T05** Organização · executor: sonnet · depende de: FV-T02, FV-T03, FV-T04
  - Aceite: pastas e nomes seguem o mapa do `CLAUDE.md`; validação igual à linha de base.
- [x] **FV-T06** Validação final · executor: sonnet · depende de: FV-T05
  - Aceite: tudo que passava na linha de base continua passando; PR aberto com base na `main`.

### F7: Ligar ao app o que já existe

Spec: `specs/ligar-tudo/spec.md` (fluxo, dados, textos e critérios CA-1 a CA-17). Cada tarefa é um PR contra a `main`. Nada liga sozinho: integrações e briefing só funcionam depois de ligados na tela de configurações.

- [x] **F7-T01** Configuração salva vale ao iniciar; serviços montados no app · P0 · depende de: F6-T04, F7-T09 · Feito: `Servicos` com recursos sob demanda e `integracao_ligada` lido na hora; `main()` lê o motor salvo (padrão Foundry, o motor escolhido vira o principal e o outro, reserva); link de Configurações do menu aponta para `/configuracoes-alfred`.
  - Link para Configurações no menu lateral (pendência da F6-T04). `main()` usa o motor, a pasta do OneDrive e as integrações salvos em `settings`. Novo `src/alfred/servicos.py` cria sob demanda conectores (perfil Playwright único), pasta, canal, portão, telemetria e fila, trocáveis por falsos nos testes; `integracao_ligada(nome)` lê o banco na hora.
  - Arquivos: `src/alfred/app.py`, `src/alfred/servicos.py`, `frontend/src/layout/MenuLateral.tsx`, `tests/test_app.py`, `tests/test_servicos.py`.
  - Aceite: CA-1 e CA-17 da spec.
- [x] **F7-T02** Chat com ferramentas e portão de confirmação · P0 · depende de: F7-T01 · Feito: `POST /alfred/chat` com laço de até 5 rodadas (mesmas regras para todos os motores); lista fechada `responder_email`, `criar_relatorio_de_modelo` (nome real da ferramenta; a spec dizia `criar_relatorio`) e `abrir_claude`, com integração conferida na hora; rotas `/alfred/acoes` (confirmar e recusar com checagem de `Origin`) e `/alfred/atalhos/abrir-claude`; chat da interface usa `/alfred/chat` e mostra cartões de confirmação; envio de e-mail continua desligado (F3-T05).
  - Rota `POST /alfred/chat` (resposta inteira, sem streaming) com o laço de ferramentas do Alfred sobre `generate(..., tools=...)`, no máximo 5 rodadas; `GET /alfred/acoes` e `POST /alfred/acoes/{id}/confirmar|recusar`, recusando `Origin` estranho. Lista fechada passa a ter `responder_email`, `criar_relatorio` e `abrir_claude`. A interface troca o chat para `/alfred/chat`, mostra o cartão de ação e o botão Abrir Claude no menu lateral. Revisar com `security-auditor` e `privacy-auditor`.
  - Arquivos: `src/alfred/chat.py`, `src/alfred/tools/registry.py`, `src/alfred/app.py`, `frontend/src/pages/ChatPage.tsx`, `frontend/src/components/Chat/CartaoAcao.tsx`, `frontend/src/layout/MenuLateral.tsx`, `frontend/src/lib/chat-alfred.ts`, `tests/test_chat.py`, `tests/smoke/`.
  - Aceite: CA-2 a CA-8 e CA-17.
- [x] **F7-T03** Resumos como ferramentas de leitura · P0 · depende de: F7-T02 · Feito: sete ferramentas `read` (`resumir_emails`, `agenda_do_dia`, `resumir_teams`, `resumir_reuniao`, `listar_documentos`, `resumir_documento`, `perguntar_documento`) sobre as funções de `automations/`, cada uma com a integração conferida na hora; saída volta ao motor entre `<dados>`; com o Foundry principal, conteúdo de terceiros não cai para a nuvem; documento com teto de 30 mil caracteres e aviso; CPF e CNPJ mascarados em todos os caminhos.
  - Ferramentas `read`: `resumir_emails`, `agenda_do_dia`, `resumir_teams`, `resumir_reuniao`, `listar_documentos`, `resumir_documento`, `perguntar_documento`, cada uma sobre a função existente em `automations/` e respeitando a integração ligada. Revisar com `privacy-auditor`.
  - Arquivos: `src/alfred/tools/resumos.py`, `src/alfred/tools/registry.py`, `tests/tools/test_resumos.py`.
  - Aceite: CA-9 e CA-17.
- [x] **F7-T04** WhatsApp ligado ao app · P1 · depende de: F7-T02 · Feito: canal WhatsApp sobe e desce com a integração (`Servicos.sincronizar_whatsapp`, chamado na subida e ao salvar a integração); mensagens guardadas só com a integração ligada; rótulo estável por conversa ("Contato N", migração 0007); `resumir_whatsapp` manda só rótulos ao motor; `enviar_whatsapp` recebe o rótulo, mostra número ou grupo na prévia e envia só depois da confirmação; pareamento só lê o estado, com checagem de origem. Limite: o bridge do OpenJarvis não envia nome de contato nem marca de grupo, então o nome não aparece (ver decisões).
  - Com `whatsapp_baileys` ligado, o app sobe `CanalWhatsApp`, chama `ligar_ao_canal` e liga a tela de pareamento ao canal real; ao desligar, desconecta. A bridge Baileys do OpenJarvis vem só com o fonte TypeScript (sem `dist/bridge.js`), e o canal falha ao conectar: o `CanalWhatsApp` passa a usar uma pasta de execução da bridge dentro da pasta de dados do Alfred (`whatsapp-bridge/`, em vez de `~/.openjarvis`), onde o `install.ps1` (F7-T10) a compila; sem ela, a tela de pareamento mostra o erro em pt-BR. Ferramentas `resumir_whatsapp` (leitura) e `enviar_whatsapp` (externa, destino só de conversa guardada no banco, envio só por `enviar_confirmado`). Revisar com `security-auditor` e `privacy-auditor`.
  - Arquivos: `src/alfred/servicos.py`, `src/alfred/tools/whatsapp.py`, `src/alfred/tools/registry.py`, `tests/channels/test_whatsapp_app.py`.
  - Aceite: CA-10 e CA-17.
- [x] **F7-T05** Agendador e briefing no app, tela de automações · P1 · depende de: F7-T03, F7-T04
  - Thread do app chama `executar_vencidas` a cada 60 s com `briefing_diario` (fontes reais) e as ferramentas de leitura; nunca ferramenta externa. `garantir_automacao_padrao` cria o briefing desligado às 07:30. Último resultado guardado (migração `0007_automation_result` com `up` e `down`, se faltar coluna) e mostrado num cartão no chat. Rotas `/alfred/automacoes` e tela Automações (item Agentes do menu).
  - Arquivos: `src/alfred/automations/app_scheduler.py`, `src/alfred/automations/rotas.py`, `src/alfred/storage/migrations/`, `frontend/src/pages/AgentsPage.tsx`, `tests/automations/test_agendador_app.py`, `tests/automations/test_rotas_automacoes.py`.
  - Aceite: CA-11, CA-12 e CA-17.
  - Feito: migração `0008_automation_result` (o plano dizia 0007, já usada pela F7-T04); thread do agendador em `app_scheduler.py`; rotas `/alfred/automacoes` (edição e liga/desliga por PATCH, como a spec); painel na tela Agentes e cartão do último resultado no topo do chat. Depende de #162 (mergear antes).
- [x] **F7-T06** Fila offline ligada às ferramentas · P2 · depende de: F7-T03
  - Ferramenta de leitura que precisa de rede, sem rede, vira pedido na `FilaOffline`; a cada 60 s, com rede (`sonda_padrao`), `processar` roda e cada resultado vira aviso em `GET /alfred/avisos`, mostrado na interface.
  - Arquivos: `src/alfred/engines/offline_queue.py`, `src/alfred/chat.py`, `src/alfred/app.py`, `frontend/src/`, `tests/engines/test_fila_app.py`.
  - Aceite: CA-13 e CA-17.
  - Feito: `chat.conversar` enfileira a leitura de navegador (e-mail, agenda, Teams, reunião) quando falha com `ErroNavegador` e a sonda diz que não há rede; o motor recebe "Sem conexão agora...". `app.iniciar_fila` roda a fila a cada 60 s, com `sonda_padrao`, e o executor só aceita as quatro leituras, sempre pelo portão. Resultados viram avisos em `GET /alfred/avisos` (entrega única), e a interface os mostra em `components/Avisos/AvisosOffline.tsx`. Verificação: `uv run pytest tests/engines/test_fila_app.py`, `npm --prefix frontend test`. Passo manual no Windows: desligar o Wi-Fi, pedir os e-mails, ligar de novo e conferir o aviso em até 60 s.
- [x] **F7-T07** Voz no app: fala com boca do avatar e escuta pelo microfone · P1 · depende de: F7-T02
  - `MotorSapi` real por `comtypes` (dependência só no Windows: `comtypes; sys_platform == 'win32'`), `POST /alfred/voz/falar` (WAV; 503 em pt-BR sem SAPI) e `POST /alfred/voz/ouvir` (faster-whisper local, devolve só texto, que entra no chat como mensagem digitada). Interface: microfone e Ctrl+Espaço, estados ouvindo/pensando/falando, lipsync no `NeuralAvatar`. Revisar com `security-auditor`. Passo manual no Windows no PR.
  - Arquivos: `src/alfred/voice/sapi_windows.py`, `src/alfred/voice/rotas.py`, `pyproject.toml`, `uv.lock`, `frontend/src/hooks/`, `frontend/src/avatar/`, `frontend/src/pages/ChatPage.tsx`, `tests/voice/test_rotas_voz.py`.
  - Aceite: CA-14, CA-15 e CA-17.
  - Feito: `voice/sapi_windows.py` (SAPI por comtypes, só Windows, com CoInitialize por chamada e flag SVSFIsNotXML); `voice/rotas.py` com `/alfred/voz/falar`, `/alfred/voz/ouvir` e `/alfred/voz/disponivel` (origem conferida antes de ler o corpo; áudio com teto também sem Content-Length; leitura fora do event loop). Interface: o ditado vira WAV no navegador e entra no chat pelo `sendMessage`; respostas faladas pelo `lib/tts.ts`, agora com `/alfred/voz/falar`; lipsync do áudio move a boca do `NeuralAvatar` (`avatar/lipsyncAudio.ts`); estados ouvindo, pensando e falando no `PainelAvatar`; Ctrl+Espaço liga e desliga o microfone. Verificação: `uv run pytest tests/voice` (SAPI falso), `npm --prefix frontend test`. Passo manual no Windows: testar a voz pt-BR real (falar e ouvir), confirmar a constante SVSFIsNotXML e o primeiro uso do faster-whisper (baixa o modelo `base`).
- [x] **F7-T08** Telemetria real na coluna da direita · P2 · depende de: F7-T02
  - `/alfred/chat` alimenta `Telemetria` (tokens pelo `usage`, ferramentas em uso); `GET /alfred/telemetria` devolve `instantaneo(coletar_recursos())`; a coluna troca `telemetria-simulada.ts` pelos dados reais (polling de 2 s).
  - Arquivos: `src/alfred/telemetry.py`, `src/alfred/chat.py`, `src/alfred/app.py`, `frontend/src/layout/ColunaTelemetria.tsx`, `tests/test_telemetry.py`, `frontend/src/layout/ColunaTelemetria.test.tsx`.
  - Aceite: CA-16 e CA-17.
  - Feito: `chat.conversar` mede a resposta (`Telemetria`): tokens pelo `usage.completion_tokens`, latência até a primeira resposta do motor, e ferramentas em uso durante a chamada. `GET /alfred/telemetria` devolve CPU e RAM reais com a última resposta, com verificação de origem. A coluna consulta a rota a cada 2 s (`layout/ColunaTelemetria.tsx`, `lib/telemetria-api.ts`); `telemetria-simulada.ts` foi removido. Verificação: `uv run pytest tests/test_telemetry.py`, `npm --prefix frontend test -- --run src/layout`. Passo manual no Windows: conferir se CPU e RAM batem com o Gerenciador de Tarefas e se a vazão aparece depois de uma resposta.

- [x] **F7-T09** Dependências de produção que faltam · P0 · depende de: —
  - Verificado em 14/12/2026: o `pyproject.toml` instala só `openjarvis[server]`. Falta `google-genai` (extra `inference-google`): com a chave configurada, o Gemini falha com `Google client not available`, ou seja, o chat online não funciona na instalação real. Falta também `faster-whisper` (extra `speech`), sem o qual a escuta não funciona. Trocar para `openjarvis[server,inference-google,speech]`, atualizar o `uv.lock` e conferir as licenças novas.
  - Arquivos: `pyproject.toml`, `uv.lock`, `tests/test_dependencias.py`.
  - Aceite: `uv run pytest tests/test_dependencias.py` passa (importa `google.genai` e `faster_whisper`; com chave falsa, o `CloudEngine` cria o cliente do Google); `uv run pytest` passa.
- [x] **F7-T10** Instalação completa no Windows · P0 · depende de: F7-T04, F7-T07, F7-T09
  - O `install.ps1` passa a deixar tudo pronto:
    - compila a bridge do WhatsApp (`npm ci` e `tsc`) em `%APPDATA%\Alfred\whatsapp-bridge`;
    - baixa o modelo `qwen3-4b` quando o Foundry Local existe;
    - pré-baixa o modelo `base` do faster-whisper;
    - confere se há voz pt-BR no SAPI e avisa como instalar se faltar;
    - cria atalhos "Alfred" no menu Iniciar e na área de trabalho, que abrem o `start.ps1` sem janela de terminal.
  - O script continua idempotente e sem administrador. Passo manual no Windows no PR.
  - Arquivos: `scripts/install.ps1`, `scripts/start.ps1`, `README.md`.
  - Aceite: o CI da F7-T11 roda o `install.ps1` (sem Foundry) e confere a bridge compilada e os atalhos; passo manual no PR.
  - Feito: `install.ps1` compila a bridge, baixa `base` (faster-whisper) e `qwen3-4b` (se o Foundry existir, aviso se falhar), confere a voz pt-BR e cria os atalhos "Alfred" (menu Iniciar e área de trabalho). O aceite automático depende da F7-T11, que ainda não existe: essa checagem foi pulada e dita no PR. Sem PowerShell no contêiner, o script não foi executado aqui. `start.ps1` não mudou. Passo manual no Windows: rodar o `install.ps1` de ponta a ponta e abrir os atalhos.
- [x] **F7-T11** CI no Windows (GitHub Actions) · P0 · depende de: F7-T09
  - Workflow `windows-latest` em cada PR e na `main`, que roda:
    - `scripts\install.ps1`;
    - `uv run pytest` e `npm --prefix frontend test`;
    - ruff e mypy;
    - o build da interface e `uv run pytest tests/smoke`.
  - Sem segredos: os testes usam motores e conectores falsos. Um job Linux roda o mesmo conjunto, sem o `install.ps1`.
  - Arquivos: `.github/workflows/ci.yml`, `README.md`.
  - Aceite: o workflow passa no PR da própria tarefa (link no PR).
  - Feito: `.github/workflows/ci.yml` com dois jobs. Linux: ruff, mypy, pytest com cobertura, vitest, build e smoke. Windows: `scripts\install.ps1`, confere a bridge compilada e os dois atalhos, depois pytest, vitest, ruff, mypy, build e smoke. Aceite: verificado pelo próprio CI no PR (link no PR).
- [x] **F7-T12** Instalador `.exe` do Alfred · P1 · depende de: F7-T10, F7-T11
  - Instalador Inno Setup por usuário (`PrivilegesRequired=lowest`, sem administrador e sem Rust). Ele leva:
    - o projeto e a interface compilada;
    - a bridge do WhatsApp compilada;
    - o `uv.exe` e um Node.js portátil.
  - Ao instalar, roda os passos do `install.ps1` com essas cópias e cria os atalhos. Na desinstalação, remove o programa e pergunta antes de apagar `%APPDATA%\Alfred`, onde ficam o banco, o perfil do navegador e a sessão do WhatsApp.
  - O CI gera o `.exe` em tag `v*` e o publica como release do GitHub, com as licenças de terceiros (`NOTICE`, uv, Node). O `.exe` não é assinado: o README explica o aviso do SmartScreen. A instalação precisa de internet para as dependências do Python e o Chromium.
  - Atualiza a linha "Build desktop" do `CLAUDE.md`.
  - Arquivos: `installer/alfred.iss`, `.github/workflows/release.yml`, `README.md`, `NOTICE`, `CLAUDE.md`.
  - Aceite: o workflow de release gera `Alfred-Setup-<versão>.exe` numa tag de teste; o instalador roda em `windows-latest` em modo silencioso (`/VERYSILENT /CURRENTUSER`) e depois `uv run alfred --help` (ou o smoke test) passa na pasta instalada; passo manual no PR.
  - Feito: `installer/montar.ps1` (uv 0.11.32 e Node.js 22.24.0 com SHA-256 conferido, npm 11.19), `installer/alfred.iss`, `scripts/instalar-embutido.ps1`, `.github/workflows/release.yml` (job de teste silencioso e pré-release em tag `v*`), README, NOTICE e CLAUDE.md. Desvios: o `alfred --help` não existe (o comando sobe o servidor), então o teste confere `import alfred.app` no `.venv` instalado; a bridge do WhatsApp é compilada pelo `install.ps1` na instalação (não é embutida), porque o canal lê a pasta do OpenJarvis. Aceite: o workflow de release numa tag de teste (`v0.0.0-teste`), apagada depois; passo manual no PR.

### Fase de implementação em produção (`executor: implantar`)

Executada por `/implantar` (Opus). Produção é o instalador Windows publicado como release. Todas dependem de FV-T06.

- [ ] **FP-T01** Prontidão para produção · executor: implantar · depende de: FV-T06
  - Aceite: migrações pendentes revisadas com `down`; teste de instalação do `release.yml` passando na tag candidata; variáveis de produção conferidas pela existência, sem ler valores.
- [ ] **FP-T02** Integrar a pilha de PRs e fechar a versão · executor: implantar · depende de: FP-T01
  - Aceite: todos os PRs da pilha mergeados na `main` com CI verde, de baixo para cima; tag `vX.Y.Z` criada depois de confirmação.
- [ ] **FP-T03** Publicar, verificar e registrar · executor: implantar · depende de: FP-T02
  - Aceite: release publicada depois de confirmação; app instalado abre e `/health` responde em `127.0.0.1:8765`; registro em `docs/IMPLANTACAO.md`; plano de volta testado por escrito.

## 6. Sugestões fora do escopo
- (F7-T02, auditoria de segurança) Checagem de `Host` além de `Origin` em todas as rotas do Alfred. Origens de desenvolvimento (Vite em outra porta) e da webview do Tauri ainda não estão na lista: hoje Confirmar e Recusar dão 403 nesses modos. Validar no build Windows.
- (F7-T02, auditoria de privacidade) Mostrar o endereço do destinatário no cartão de resposta, não só o nome. Imagens em markdown da resposta do motor deveriam ser trocadas por texto (CSP `img-src`).
- (F7-T02, auditoria de segurança) `abrir_claude` é classificada como leitura, então abre sem confirmação. Decidir se abrir página é leitura ou ação externa.
- (F7-T02) Pendências de ação não têm prazo nem limite de quantidade; limpar as antigas.
- (F7-T07, auditoria de segurança) Mostrar o texto ditado na caixa e enviar só com Enter ou botão, em vez de enviar sozinho. Hoje o ditado vai direto ao chat, como a spec pede.
- (F7-T07) Limitar o atalho Ctrl+Espaço ao foco na caixa de chat, ou torná-lo configurável (hoje é global e tira o atalho de idioma do Windows).
- (F7-T07) Com pesquisa profunda ligada, o texto segue para `streamResearch`, não para `/alfred/chat`. Confirmar que é só leitura e documentar.
- (F7-T07) Trocar o WAV em disco por `SAPI.SpMemoryStream` (sem texto da resposta gravado em arquivo). Hoje a limpeza de sobras só roda ao criar as rotas.
- (F7-T07) `entrada_de_voz` em `voice/stt.py` não é usada por nenhuma rota; remover no `/validar-e-limpar` ou ligar só com teste.
- (F7-T07) Checagem de `Host` (DNS rebinding) no app inteiro, não só na voz.
- (F7-T10) O comando `foundry model download qwen3-4b` não foi verificado (a CLI não está no contêiner e o código do Alfred não o usa). Confirmar no Windows; hoje o passo só avisa se falhar.
- (F7-T02) Quando a primeira ferramenta de leitura de conteúdo externo entrar, envolver o resultado em `<dados>` (com `neutralizar`) e registrar a exigência na spec.

- (F1-T04) Telemetria do frontend copiado do OpenJarvis (`posthog-js`, `src/lib/analytics.ts`, `OptInModal`): resolvida, removida na F1-T05.

- (F7-T03, auditoria de privacidade) Teams: na primeira leitura não há ponto guardado, então todas as mensagens da janela seguem ao motor, sem limite de chats nem de tempo. Limitar a primeira leitura (ex.: 24 horas) e o número de chats por pedido.
- (F7-T03, auditoria de privacidade) Teams: mensagens além das 30 enviadas ao motor são marcadas como lidas sem serem resumidas (`automations/teams_summary.py`). Marcar como lida só a última mensagem efetivamente resumida. Isto é bug, não só privacidade.
- (F7-T03, auditoria de privacidade) Agenda: o link de entrada da reunião vai à lista enviada ao motor. Tirar o link da lista e considerar devolver a lista direto ao usuário, sem nova rodada. Exige ajustar o teste `tests/automations/test_agenda.py`.
- (F7-T03, auditoria de privacidade) Lista de documentos: caminhos completos vão ao motor; devolver a lista só ao usuário.
- (F7-T03, auditoria de privacidade) Cache de reunião no SQLite é chaveado por título e dia; o título vem do modelo. Chavear pelo id da reunião.
- (F7-T03, auditoria de privacidade) Histórico do chat: respostas com resumos de terceiros voltam ao motor nos turnos seguintes. Excluir do histórico o conteúdo de ferramentas de leitura (manter turnos do usuário e o texto final curto). Frontend não verificado.
- (F7-T03, auditoria de privacidade) Visibilidade: o rótulo do motor nos resumos mostra o principal, não o que respondeu. Com o Foundry principal a queda não usa a nuvem, então hoje não há divergência; reavaliar se a reserva para a nuvem voltar.

- (F7-T04, auditoria de segurança) Pendência é criada mesmo quando a prévia já é uma recusa ("Não será enviado"), em `src/alfred/tools/confirm.py`. Não criar pendência nesse caso.
- (F7-T04, auditoria de segurança) Conexão SQLite do canal nunca é fechada (`abrir_conexao_entre_threads`). Fechar no desligamento e proteger o handler com trava.
- (F7-T04, auditoria de segurança) Ligar e desligar a integração em sequência rápida pode deixar o canal numa ordem errada, porque a subida acontece fora da trava. Serializar a sincronização com uma fila de um item.
- (F7-T04, auditoria de segurança) Pareamento sem checagem de `Host` (risco de DNS rebinding para ler o QR). Entra junto com a checagem de `Host` já listada na F7-T02.
- (F7-T04, auditoria de privacidade) Resumo de WhatsApp não tem teto de conversas por execução: cada conversa com novidades vira uma chamada ao motor (cota gratuita). Juntar conversas pequenas ou limitar o número por pedido.
- (F7-T04, auditoria de segurança) Texto de envio que veio de conteúdo lido (injeção de prompt) passa à prévia sem aviso. Avisar na prévia quando o texto foi sugerido a partir de mensagem recebida.
- (F7-T06) Avisos da fila ficam só na memória: um reinício do app perde os avisos já gerados, mas não os pedidos pendentes (que estão no SQLite). Guardar avisos em tabela exige migração própria.
- (F7-T06) A detecção de "sem rede" usa `ErroNavegador` mais a sonda TCP, que testa só a nuvem. A conexão com Outlook/Teams pode falhar de outro jeito; confirmar no Windows com o Wi-Fi desligado.
- (F7-T06, observado no CI local) A suíte completa tenta conexões reais a hosts da Microsoft e a `alfred.test` em testes de conectores e configurações, bloqueadas pelo proxy do contêiner. Os testes passam, mas testes não deveriam sair para a rede: revisar com `testing.md`.

## 7. Decisões tomadas

| Data | Tarefa | Pergunta | Escolha |
|---|---|---|---|
| 14/12/2026 | F1-T01 | Qual branch usar por tarefa: `feat/<ID>-<slug>` (um PR por tarefa, encadeado) ou só `claude/brave-edison-mkwnxt` (um PR acumulado)? | `feat/<ID>-<slug>` por tarefa, com PR contra a `main` (Recomendado) |
| 14/12/2026 | F1-T05 | O que fazer com a telemetria copiada do OpenJarvis (posthog-js, `lib/analytics`, tela de opt-in)? | Remover (Recomendado) |
| 14/12/2026 | F1-T05 | O placar (leaderboard) envia nome, e-mail e estatísticas ao Supabase do OpenJarvis. O que fazer? | Remover telemetria e placar (Recomendado) |
| 14/12/2026 | F1-T05 | Qual logo usar, já que o plano exige logo próprio e o arquivo não existe no repositório? | Monograma "A" em SVG, que pode ser trocado depois (Recomendado) |
| 14/12/2026 | F1-T05 | Quanto da interface traduzir nesta tarefa? | Toda a interface em pt-BR (Recomendado) |
| 14/12/2026 | F1-T05 | Nome do app nos passos de iMessage, Apple Notes e Apple Contacts ("OpenJarvis.app")? | Manter OpenJarvis.app (Recomendado) |
| 14/12/2026 | F1-T05 | Conectores só de macOS (iMessage, Apple Notes, Apple Contacts) no Windows? | Ocultar no Windows, mantendo o código (Recomendado) |
| 14/12/2026 | F1-T05 | Rótulos de telas de terceiros (Slack, Google etc.) e "Client ID"/"Client Secret": inglês ou português? | Manter em inglês entre aspas (Recomendado) |
| 14/12/2026 | F1-T05 | Nome do agente criado automaticamente ("My Assistant") é payload da API. Trocar? | Manter por ora (Recomendado) |
| 14/12/2026 | F1-T05 | Logo: qual usar? | Logo enviado pelo autor (image_b9c40b39.jpg), redimensionado para todos os ícones |
| 14/12/2026 | F1-T07 | Menu da central: o que acontece com as rotas que saem do menu (Fontes de dados, Registros, Primeiros passos)? | Continuam acessíveis pela URL, fora do menu (decidido sem pergunta, a pedido de continuar o plano) |
| 14/12/2026 | F1-T07 | A lista de conversas da barra lateral antiga? | Fica dentro do item Chat, abaixo do botão Nova conversa |
| 14/12/2026 | F1-T07 | Ferramentas, sem tela própria ainda? | Página de espera, até a F3 (decidido sem pergunta) |
| 14/12/2026 | F1-T08 | Avatar em WebGL (three.js) ou Canvas 2D? | Canvas 2D: a tarefa pede a opção mais leve, e não exige dependência nova (escolha da tarefa) |
| 14/12/2026 | F2-T01 | Modelo do preset Claude, ainda não liberado: como tratar? | Sem modelo padrão: resolver recusa com mensagem clara até o modelo ser informado (decidido sem pergunta, pela tarefa) |
| 14/12/2026 | F2-T02 | Como o Foundry Local será instalado na máquina corporativa? | winget sem administrador (Recomendado) |
| 14/12/2026 | F3-T01 | Como o login no Microsoft 365 deve acontecer? | Janela visível; o usuário entra uma vez, sem senha guardada (Recomendado) |
| 14/12/2026 | F3-T01 | Como detectar sessão expirada? | Redirecionamento para tela de login (host da Microsoft); sem depender de texto da página (Recomendado) |
| 14/12/2026 | F3-T01 | Onde fica o perfil do navegador? | `browser-profile/` em `%APPDATA%\Alfred`, fora do repositório (Recomendado) |
| 14/12/2026 | F3-T02 | Quais pastas do Outlook ler além da Caixa de Entrada? | Todas as pastas do painel lateral, somente leitura (escolha do usuário) |
| 14/12/2026 | F3-T03 | Como ler os próximos 7 dias da agenda? | Semana atual + próxima semana (clique em "Próxima semana"), filtrando hoje + 7 dias (Recomendado) |
| 14/12/2026 | F3-T04 | Qual período o resumo de e-mails deve cobrir quando o usuário pede só "resuma meus e-mails"? | Todos os não lidos da Caixa de Entrada (escolha do usuário; a recomendação era últimas 24 h) |
| 14/12/2026 | F3-T05 | O envio real de resposta deve ficar ligado sem a tela de confirmação? | Envio desligado por padrão até a confirmação na tela existir; rascunho e portão de confirmação implementados (Recomendado) |
| 14/12/2026 | F4-T02 | Como achar o resumo (recap) de uma reunião encerrada? | Pelo título e data na lista de reuniões do Teams Web, não pelo link da agenda (Recomendado) |
| 14/12/2026 | F4-T02 | Qual formato de transcrição baixar quando o Teams oferecer os dois? | .vtt (Recomendado) |
| 14/12/2026 | F4-T04 | Como o Alfred sabe quem é o usuário, para destacar menções a ele? | Nome guardado nas configurações (tabela settings), informado pelo usuário (Recomendado) |
| 14/12/2026 | F4-T04 | O "último resumo" de cada chat deve guardar o quê no SQLite? | Data e id da última mensagem resumida (Recomendado) |
| 14/12/2026 | F5-T01 | Onde o QR code do WhatsApp deve aparecer para o primeiro login? | Na própria interface do Alfred (Recomendado) |
| 14/12/2026 | F5-T01 | Qual biblioteca desenha o QR code? | Biblioteca Python `qrcode` no servidor, mostrando SVG na interface (Recomendado) |
| 14/12/2026 | F2-T04 | O rótulo do motor em cada resposta, sem o campo `motor` do OpenJarvis? | Verificado: o campo não existe no pacote fixado. Tarefa marcada BLOQUEADA (escolha do usuário: bloquear se não der para verificar agora) |
| 14/12/2026 | F6-T04 | O login no Microsoft 365 entra na tela, se o fluxo ainda não existe? | Criar o login agora, pelo login assistido da F3-T01 (escolha do usuário) |
| 14/12/2026 | F6-T05 | Como o Alfred será empacotado na máquina corporativa? | Tauri (.exe) (escolha do usuário; a recomendação era scripts .ps1) |
| 14/12/2026 | F6-T05 | Como o .exe inicia o backend Python? | Backend empacotado como sidecar (escolha do usuário, Recomendado) |
| 14/12/2026 | F6-T05 | Como seguir, já que o Tauri exige reescrever o shell e não dá para verificar o `.exe` neste contêiner? | Voltar aos scripts .ps1 (escolha do usuário, Recomendado). O `.exe` Tauri fica fora desta entrega |
| 14/12/2026 | F6-T04 | A chave do Gemini digitada na tela vale de imediato? | Guardar no SQLite e avisar para reiniciar (escolha do usuário, Recomendado) |
| 14/12/2026 | F5-T02 | A migração do WhatsApp usa o número 0004, já ocupado por F4-T04? | `0005_whatsapp_messages` (Recomendado) |
| 14/12/2026 | F5-T02 | Auditoria: guardar o nome de exibição do WhatsApp para o resumo dizer quem falou? | Escolha do usuário: nome, enviando só o primeiro nome. Não é possível: o bridge Baileys do OpenJarvis fixado não envia nome (só `sender` e texto). Substituída pelo rótulo "Contato N" (escolha do usuário, Recomendado) |
| 14/12/2026 | F5-T02 | Mensagens que não cabem nas 30 do resumo? | Manter com aviso no texto (escolha do usuário, Recomendado) |
| 14/12/2026 | F5-T03 | Ler .xlsx e .pptx, que não têm biblioteca no projeto? | Adicionar openpyxl e python-pptx (escolha do usuário). Stubs de tipo `types-openpyxl` em dev (Recomendado para o mypy) |
| 14/12/2026 | F5-T04 | Documentos com CPF, CNPJ ou número de processo podem ir ao Gemini gratuito? | Reduzir CPF e CNPJ para marcadores e enviar ao Gemini (escolha do usuário, Recomendado). Números de processo ficam |
| 14/12/2026 | F5-T04 | Pergunta sem nenhuma palavra em comum com o documento? | Não chamar o motor; devolver pedido de reformulação (escolha do usuário, Recomendado) |
| 14/12/2026 | F5-T05 | Quais tarefas com documentos entram primeiro? | Relatório a partir de modelo .docx (escolha do usuário, Recomendado). Planilha e ata ficam para depois |
| 14/12/2026 | F6-T01 | Como as automações rodam, já que o agendador do OpenJarvis usa o agente com ferramentas? | Só funções de leitura do Alfred; ação externa não roda pelo agendador (escolha do usuário, Recomendado) |
| 14/12/2026 | F6-T01 | A migração `0005_automations` do plano colide com a do WhatsApp? | `0006_automations` (escolha do usuário, Recomendado) |
| 14/12/2026 | F6-T06 | Como chamar a voz do Windows (SAPI) sem passar texto por shell? | `ctypes` direto na API COM, sem dependência nova (escolha do usuário, Recomendado) |
| 14/12/2026 | F6-T07 | Qual modelo do faster-whisper usar por padrão em CPU? | `base` (escolha do usuário, Recomendado); `small` só se o usuário pedir |
| 14/12/2026 | F2-T04 | Como destravar a F2-T04 sem o campo `motor` do OpenJarvis? | Dividir: F2-T04 fica concluída com chip e endpoint; o rótulo por resposta vira F2-T04b, ainda bloqueada (escolha do usuário, Recomendado) |
| 14/12/2026 | F6-T08 | Declarar psutil no pyproject.toml, já que ele vem do OpenJarvis? | Declarar `psutil` (versão já travada no uv.lock) e `types-psutil` para o mypy (escolha do usuário, Recomendado) |
| 14/12/2026 | FV-T02 | Remover o código morto do frontend herdado do OpenJarvis (24 arquivos, `components.json` e 5 dependências npm)? | Remover (escolha do usuário, Recomendado) |
| 14/12/2026 | FV-T02 | O shell Tauri (`src-tauri`, scripts e plugins npm do Tauri) ainda serve, com a F6-T05 entregue em scripts .ps1? | Manter por ora (escolha do usuário, Recomendado) |
| 14/12/2026 | F7 | Como entregar a ligação ao app dos blocos já prontos? | Uma spec e um PR por bloco (F7-T01 a F7-T08) (escolha do usuário, Recomendado) |
| 14/12/2026 | F7 | Como o chat usa as ferramentas com o portão? | Rota própria `/alfred/chat` com o laço de ferramentas do Alfred (escolha do usuário, Recomendado) |
| 14/12/2026 | F7 | O que o app liga sozinho ao subir? | Nada: integrações e briefing só depois de ligados pelo usuário (escolha do usuário, Recomendado) |
| 14/12/2026 | F7 | Onde roda a voz? | No servidor Python (SAPI e faster-whisper) (escolha do usuário, Recomendado) |
| 14/12/2026 | F7 | Como os resumos chegam ao usuário? | Ferramentas de leitura no chat; o briefing usa as mesmas funções (escolha do usuário, Recomendado) |
| 14/12/2026 | F7 | A rota `/alfred/chat` responde com streaming? | Não: resposta inteira (escolha do usuário, Recomendado) |
| 14/12/2026 | F7 | Como implementar o SAPI real? | `comtypes`, só no Windows; substitui a decisão de `ctypes` da F6-T06 (escolha do usuário, Recomendado) |
| 14/12/2026 | F7 | Incluir envio de WhatsApp pelo chat? | Sim, ferramenta externa com portão (escolha do usuário, Recomendado) |
| 14/12/2026 | F7 | Quem executa os blocos da F7? | `/executar-plano` (escolha do usuário) |
| 14/12/2026 | F7 | O que falta para gerar a aplicação? | Verificado: faltam `google-genai` e `faster-whisper` (F7-T09), a bridge compilada do WhatsApp (F7-T04/T10) e os modelos e atalhos na instalação (F7-T10) |
| 14/12/2026 | F7 | Como distribuir a aplicação pronta? | Instalador `.exe` (Inno Setup, por usuário, sem administrador), gerado no CI como release; os scripts `.ps1` continuam como alternativa (escolha do usuário) |
| 14/12/2026 | F7 | Incluir CI no Windows? | Sim, GitHub Actions em `windows-latest` (escolha do usuário, Recomendado) |
| 14/12/2026 | F7-T10 | O download do modelo `base` do faster-whisper falhou por TLS no PC do usuário (huggingface.co inacessível). Como não travar a instalação? | Embutir o modelo no instalador `.exe` (`installer/montar.ps1`, SHA-256 conferido) e copiá-lo para o cache do Hugging Face no `install.ps1`; sem o pacote, a falha do download vira aviso (escolha do usuário, Recomendado) |
| 14/12/2026 | FU-T09 | Interface como aba do navegador ou aplicativo? | Aplicativo Electron (pedido do usuário, duas vezes); o servidor sobe escondido e o navegador não abre mais pelo app |
| 14/12/2026 | FU-T02 | Manter a opção de apontar para outro servidor? | Não: a tela fala só com o servidor que a serviu; PWA removido (decisão do plano, pedido do usuário por um aplicativo, não uma aba) |
| 14/12/2026 | FU-T03 | Qual o motor padrão de uma instalação nova? | Gemini (Recomendado): combina com o CLAUDE.md e com o cartão de chave; sem chave o app cai no Foundry |
| 14/12/2026 | FU-T03 | Como integrar o ChatGPT? | Usuário pediu login com a conta do ChatGPT; sem API oficial conhecida para isso, fica pendente de verificação (ver plano FU-T17) |
| 14/12/2026 | FU-T06 | Como resolver a fala sem voz pt-BR no Windows? | Embutir a voz neural do Piper (baixada no build, pelo GitHub Actions) com a voz do Windows de reserva; licença GPL do Piper e da voz a conferir pelo autor |
| 2026-12-14 | FU-T19 | Modelo do Gemini: o `gemini-2.5-flash` deu 404 (aposentado para contas novas). Como escolher? | O Alfred mede os modelos Flash disponíveis (os 4 que responderam mais os novos que a API listar) e usa o mais rápido; refaz a medição toda semana e quando o modelo falhar. `ALFRED_MODELO_GEMINI` fixa um modelo. |
| 2026-12-14 | FU-T19 | O `gemini-flash-latest` é o padrão; a escolha automática pode trocá-lo? | Fica no latest e só troca se outro responder pelo menos 30% mais rápido; se o latest falhar, vale o mais rápido dos outros. |
| 15/12/2026 | FU-T20 | O que o Alfred deve desligar, qual Teams, como abrir programas e o que confirmar? | Desligar o Windows e encerrar a chamada do Teams (app do PC, Ctrl+Shift+H); abrir programas por nome. Depois o usuário pediu: bloquear, encerrar a chamada e abrir programas sem confirmação; só desligar o Windows confirma. Programas: todos os instalados (atalhos do Menu Iniciar) mais a lista cadastrada em Configurações. |
| 15/12/2026 | FU-T05 | O avatar com rosto já está no código; comparar lado a lado com a referência antes de fechar? | Considerar feito, sem nova comparação. |
| 15/12/2026 | FU-T17 | Como integrar o ChatGPT sem saber se a OpenAI permite login de terceiros com a assinatura? | Pesquisar nas fontes oficiais da OpenAI e propor em spec antes de codar; nada de automação de navegador não oficial. |
| 15/12/2026 | FU-T17 | Aprovar a spec do motor OpenAI e implementar o login com a conta do ChatGPT (uso do plano, em preview)? | Aprovada. Implementar o login com a conta do ChatGPT; o modo por chave de API fica para depois. |
| 15/12/2026 | FU-T17 | Implementar o modo chave de API da OpenAI? | Sim. Implementado reaproveitando o motor da API Responses (sem o `CloudEngine`), motor ativo `openai`, chave em `OPENAI_API_KEY` ou na tela (SQLite local). |
| 15/12/2026 | FU-T14 | Licença do `piper-tts` (GPL-3.0) embutido no instalador: como seguir? | Manter e documentar (Recomendado); NOTICE e README já citam a licença. |
| 15/12/2026 | FU-T17 | Remover do ambiente os hosts da OpenAI liberados para a pesquisa? | Sim; removidos `help.openai.com`, `platform.openai.com` e `developers.openai.com`. |
| 15/12/2026 | FU-T16 | A skill `/corrigir-e-revisar` não existe; como fazer a rodada dos caçadores? | Revisão com `/code-review` e os agentes `code-reviewer` e `security-auditor`, com PR de correção por achado. |
| 15/12/2026 | FU-T14 | Próximo passo? | Investigar o crash de SAPI/COM no Windows: a sondagem da voz do Windows passa a rodar em processo à parte. |
| 15/12/2026 | FU-T16 | `encerrar_chamada_teams` deve exigir confirmação na tela (revisores recomendam)? | Não: manter sem confirmação (decisão consciente do usuário, mais rápido por voz). Risco aceito: voz mal transcrita ou texto malicioso lido pelo motor pode derrubar uma chamada. |
| 15/12/2026 | FU-T16 | Ações que esperam confirmação nunca expiravam. Criar prazo? | Expirar em 10 minutos (Recomendado). |
| 15/12/2026 | FU-T16 | `abrir_programa` abre terminais (PowerShell, cmd) sem confirmação. O que fazer? | Pedir confirmação só para terminais e o editor do registro; os demais programas continuam abrindo direto. |
| 15/12/2026 | FU-T21 | O login do Microsoft 365 fica em Configurações; o usuário esperava uma aba. Onde fica? | Aba própria no menu (Recomendado); Configurações só aponta para ela. O WhatsApp também ganhou a aba que o texto já citava. |
| 15/12/2026 | FU-T21 | O Alfred não tem anexo de imagem (nem tela, nem servidor). Criar? | Sim, escrever a spec antes (Recomendado). |
| 15/12/2026 | FU-T21 | A chave do Gemini só tinha o formato conferido ao salvar, e a troca de motor só valia ao reabrir. O que muda? | Pedido do usuário: a chave é testada no Google ao salvar (recusada não é gravada; sem rede, grava com aviso); Gemini e Foundry trocam na hora; falha do motor vira mensagem em português em vez de 500 sem texto. |
| 15/12/2026 | FU-T22 | Ao abrir o app aparecem duas janelas, uma preta. Por quê? | A janela era criada cedo demais por um segundo disparo do app (atalho ou início com o Windows) enquanto o servidor ainda subia, e depois o fluxo normal criava outra. Agora não se cria janela antes de o servidor responder. |
| 15/12/2026 | FU-T22 | No PC do usuário o chat dizia "Sem motor disponível" mesmo com chave. Por quê? | A sonda TCP de 2 s ao Google decidia sozinha se o Gemini era tentado; sem Foundry instalado, o Gemini passa a ser tentado de qualquer forma e a mensagem diz o motivo. Diagnóstico em Configurações testa conexão, chave, Foundry, Chromium e WhatsApp na máquina do usuário. |
| 15/12/2026 | FU-T22 | Microfone, WhatsApp e Outlook "não funcionam". | O microfone começava desligado e a opção só existia na tela antiga; WhatsApp, Outlook e Teams nascem desligados e o interruptor ficava só em Configurações. Microfone ligado por padrão com opção em Configurações; interruptores dentro das abas WhatsApp e Microsoft 365. |
| 15/12/2026 | FU-T23 | O chat dizia "sem conexão com o Google" mesmo com chave válida e Google acessível. Por quê? | O motor de nuvem do OpenJarvis só lê a chave ao iniciar: com a chave salva depois, o cliente do Google não existia e o erro era mostrado como falha de rede. Agora a chave salva vale na hora (o motor é recriado) e o erro diz o motivo real. |
| 15/12/2026 | FU-T23 | Qual modelo do Gemini é o padrão? | Pedido do usuário: `gemini-flash-lite-latest`. Com a chave real, `gemini-flash-latest` deu 503 e ficou 45 s sem responder, e o lite respondeu em 1 a 2 s. A escolha automática continua podendo trocar. O cliente do Google ganhou limite de 45 s e erro 5xx passa a cair no Foundry. |
| 15/12/2026 | FU-T23 | O WhatsApp não conecta mesmo com o diagnóstico "ligado, sem erro". Por quê? | O Electron abre o servidor com o PATH do usuário, sem o Node do instalador, e o canal do OpenJarvis só registra o erro e segue sem levantar exceção. Agora o Alfred põe o Node embutido no PATH, trata o status de erro da ponte, e o diagnóstico checa Node, ponte e a abertura real do Chromium. Causa raiz não confirmada no Windows real. |
| 15/12/2026 | FU-T24 | O Foundry Local aparece como "não encontrado" mesmo instalado. Por quê? | O diagnóstico escondia o motivo. Agora ele mostra o erro real, e o comando `foundry` roda com a pasta de atalhos da loja no PATH e sem quebrar com texto fora do UTF-8. Causa raiz não confirmada no Windows real. |
| 15/12/2026 | FU-T24 | O chat dava "o motor não achou o modelo" (404) mesmo com chave válida. Por quê? | O `google-genai` 3.x usa a API estável `v1` por padrão, onde os aliases `-latest` e os modelos preview não existem. O cliente do Google agora fixa `v1beta`. Descoberto pelo novo log do servidor. |
| 15/12/2026 | FU-T24 | Como o usuário envia o que acontece no PC dele? | Pedido do usuário: log do servidor (`servidor.log`, sem chaves nem nome de usuário) com botões Baixar log e Copiar log em Configurações > Diagnóstico. O instalador pergunta se quer atualizar ou desinstalar quando já está instalado, e a desinstalação apaga a pasta inteira, a ponte do WhatsApp e o log de instalação. |
| 15/12/2026 | FU-T25 | O WhatsApp fica sem QR e sem erro no log. Por quê? | A bridge do OpenJarvis (Baileys 7.0.0-rc.9) traz fixa a versão 2.3000.1027934701 do WhatsApp Web; a atual passa de 2.3000.1058xxxxxx. Cliente antigo é recusado e a bridge reconecta sem parar, sem QR nem erro (reproduzido aqui: milhares de reconexões por segundo). O OpenJarvis ainda descarta o stderr e as linhas fora do protocolo. Corrigido: a cópia da bridge (`compilar-bridge.ps1`, cada troca conferida) busca a versão atual, espera 3 s entre reconexões e escreve o motivo do fechamento no stderr; o canal grava stdout, stderr e o fim do processo no log (sem QR, chaves ou telefones) e a tela diz o que conferir depois de 45 s sem QR. A causa é a hipótese mais forte, não confirmada no WhatsApp real. |
| 15/12/2026 | FU-T25 | O chat só respondeu a primeira mensagem. Por quê? | O log mostra 503 "high demand" do Google no `gemini-flash-lite-latest` e nenhum Foundry para assumir. Agora o roteador tenta até 3 modelos da lista (503, 404 e 429 passam ao próximo; erro de chave não), procura o Foundry de novo sob demanda (no máximo a cada 60 s) e o erro fica fixo na tela com "Tentar de novo". O streaming (pesquisa profunda) não troca de modelo. |
| 15/12/2026 | FU-T25 | Por que o Foundry segue "não informou o endereço"? | Causa não confirmada (a saída real do comando nunca chegou ao log). O Alfred agora espera o serviço responder depois do `foundry service start` (até ~16 s), aceita o endereço na saída do `start`, ignora NULs de UTF-16 e mostra o que o Foundry respondeu na mensagem e no log. |
| 15/12/2026 | FU-T25 | Por que o microfone "não fez nada"? | Não reproduzido: no Chromium com microfone falso o clique grava e envia o áudio. A falha do Electron/Windows não deixa rastro. A tela passa a relatar ao log do servidor (`POST /alfred/log/interface`, limitado, redigido) os erros do microfone, da escuta, do chat e os não tratados, e a mostrá-los fixos em vez de um aviso passageiro. |
| 15/12/2026 | FU-T25 | O login do Microsoft 365 não abriu janela e o log não mostrou erro. Por quê? | O log passa de 5 minutos sem erro; o login só espera 300 s depois de abrir a página, então o código travou antes: na trava do perfil (sem prazo), na partida do driver do Playwright (sem prazo) ou no lançamento do Chromium (180 s por padrão). Causa exata não confirmada. Agora cada etapa tem prazo (perfil 20 s, driver 60 s, Chromium 60 s), vira erro em pt-BR na tela e no log, e as etapas são registradas. O modo visível foi conferido no Chromium sob tela virtual (Linux); no Windows, só o teste do usuário confirma. |
| 15/12/2026 | FU-T25 | Que outros erros havia no log? | `GET /health` deu 503 quando o motor foi marcado fora: o Electron usa esse endereço para saber se o servidor subiu, então sem internet e sem Foundry o Alfred nem abria. `/health` agora responde 200 sempre que o servidor responde. Também saíram do log os avisos benignos do SDK do Google ("AFC is enabled", "non-text parts"). Sem explicação: o POST do chat às 13:56:15 não tem linha de acesso. |

## 8. Estratégia de testes

- **Unidade:** pytest em `tests/` espelhando `src/alfred/`; vitest no frontend.
- **Integração sem serviços reais:** Playwright headless contra HTML sintético (`tests/fixtures/pages/`), motores falsos e `respx` para HTTP, processo falso para o bridge do Baileys.
- **Smoke:** `tests/smoke` sobe o servidor do Alfred com tudo falso e confere as rotas principais.
- **Manual no Windows:** cada PR que depende de serviço real descreve o passo a passo para o usuário validar.
- **Meta:** 80% de cobertura em `src/alfred`.

## 9. Riscos e mitigação

| Risco | Impacto | Probabilidade | Plano de ação |
|---|---|---|---|
| A Microsoft muda o Outlook Web ou o Teams Web e os seletores quebram | Alto | Alta | Seletores centralizados por página, por papel e rótulo; `PageChangedError` claro; fixtures atualizáveis |
| A TI da empresa vê a automação do navegador como violação de política | Alto | Média | Somente leitura por padrão; uso só da sessão do próprio usuário; confirmar com a TI |
| Banimento da conta do WhatsApp pelo uso do Baileys | Alto | Média | Risco aceito; integração desligada por padrão; envio só com confirmação; pouco volume |
| Dados da empresa usados pelo Google (Gemini gratuito) | Alto | Alta | Enviar o mínimo; indicador do motor; `privacy-auditor`; migrar para o plano pago ou para o Claude quando possível |
| Cota gratuita do Gemini estoura | Médio | Média | Script antes de LLM; roteador cai para o local em erro 429 |
| Foundry Local também bloqueado ou lento na CPU | Médio | Média | Pergunta na F2-T02; modo offline opcional; aviso "sem conexão" |
| Mudança no OpenJarvis quebra o Alfred | Médio | Baixa | Dependência fixada em commit; só atualizar com testes verdes |
| PRs abertos contra a `main` com branches encadeadas: o diff de um PR inclui as tarefas anteriores ainda não mergeadas, e mudar um PR de baixo exige atualizar os de cima | Médio | Alta | Mergear na ordem das tarefas (o corpo diz "Depende de #N"); tarefas pequenas |
| A limpeza final remove algo ainda usado (registro por nome, config) | Alto | Média | `/validar-e-limpar` checa usos dinâmicos, faz commits por categoria e reverte o que quebrar |
| Build desktop exige ferramentas de administrador | Médio | Alta | Pergunta na F6-T05; interface no navegador como padrão |
| Avatar animado pesa na CPU sem GPU dedicada | Médio | Média | Limite de 30 FPS, pausa quando oculto, `prefers-reduced-motion`; opção de desligar |

## 10. Definição de pronto

Uma tarefa está pronta quando:
1. o critério de aceite passa;
2. ruff, formatação, mypy e pytest passam (e vitest, se mexeu no frontend), com cobertura de `src/alfred` ≥ 80%;
3. textos visíveis estão em pt-BR e nada do OpenJarvis foi editado;
4. a tarefa está marcada `- [x]` no mesmo commit;
5. o PR está aberto com base na `main` (indicando de qual PR depende), com os passos manuais no Windows descritos quando houver.

## 11. Cronograma

| Fase | Período |
|---|---|
| F1 Fundação | [PREENCHER] |
| F2 Motores | [PREENCHER] |
| F3 Outlook | [PREENCHER] |
| F4 Teams | [PREENCHER] |
| F5 WhatsApp e documentos | [PREENCHER] |
| F6 Automações | [PREENCHER] |
| FV Validação e limpeza | [PREENCHER] |
| 14/12/2026 | FC-r2-T01 | Como impedir que a prévia de `responder_email` divirja do destino do envio? | Abrir o e-mail pelo `id` na prévia e ignorar remetente e assunto do motor; recusar `id` inválido (Recomendado) |
| 14/12/2026 | FC-r3-T01 | Como o Alfred deve iniciar sem `GEMINI_API_KEY`? | Subir mesmo sem chave, com a tela de configurações acessível e o Foundry como motor (Recomendado) |
| 14/12/2026 | FC-r3-T02 | Qual regra para ` -- ` no meio da linha na limpeza de texto? | Cortar só se o resto tiver até 4 palavras sem pontuação final (Recomendado) |
| 14/12/2026 | F7-T01 | Quando o motor salvo é Foundry, o chat usa só o Foundry, ou a nuvem continua sendo a primeira opção? | Foundry só como reserva (primeira resposta; substituída pela decisão abaixo) |
| 14/12/2026 | F7-T01 | Pedido posterior do usuário: o Foundry deve ser o padrão e a escolha deve ser parametrizável na tela | Padrão Foundry. O motor escolhido na tela vira o principal e o outro vira reserva (roteador com `preferir_local`) |
| 14/12/2026 | F7-T02 | Nome da ferramenta de relatório na lista fechada: a spec diz `criar_relatorio`, o código tem `criar_relatorio_de_modelo` | Manter `criar_relatorio_de_modelo` (nome já usado pela F5-T05 e pelo portão) |
| 14/12/2026 | F7-T02 | Envio real de e-mail pelo chat com a confirmação na tela | Continua desligado (decisão da F3-T05): confirmar mostra o texto e avisa que nada foi enviado |
| 14/12/2026 | F7-T03 | Foundry principal fora: e-mail, Teams, reunião e documento podem ir ao Gemini? | Bloquear com mensagem clara; conteúdo de terceiros não sai da máquina (Recomendado) |
| 14/12/2026 | F7-T03 | Resumo de documento grande: qual limite de texto enviado ao Gemini? | Teto de 30 mil caracteres com aviso ao usuário (Recomendado) |
| 14/12/2026 | F7-T04 | Como guardar o nome do contato (o bridge envia só remetente, texto, id e jid)? | Rótulos "Contato N" no banco; o motor só vê o rótulo; a prévia na tela mostra número ou grupo (Recomendado). A opção "guardar o nome que o WhatsApp informa" foi escolhida, mas o bridge não envia nome: substituída por esta |
| 14/12/2026 | F7-T04 | Envio pelo chat com o nome do contato indisponível? | Envio continua, pelo rótulo, com confirmação na tela (Recomendado) |
| 14/12/2026 | F7-T05 | A migração do último resultado se chama `0007_automation_result`, mas 0007 já é da F7-T04. Renumerar? | Usar `0008_automation_result`, com `up` e `down` (decidido sem pergunta: só o número muda) |
| 14/12/2026 | F7-T05 | Rotas de edição e de liga/desliga: PUT ou PATCH? | PATCH, como a spec pede para a edição (decidido sem pergunta) |
| 14/12/2026 | F7-T05 | Onde fica a tela Automações? | Painel no topo da tela Agentes, sem rota nova (decidido sem pergunta, conforme a spec) |
| 14/12/2026 | F7-T07 | O MediaRecorder grava webm, mas a escuta aceita só WAV. Como entregar WAV? | Decodificar e gravar WAV mono no navegador, sem dependência nova no servidor (decidido sem pergunta) |
| 14/12/2026 | F7-T07 | Ditado: enviar sozinho ao chat ou só pôr na caixa? | Enviar sozinho, como a spec pede (decidido sem pergunta). Revisão antes do envio fica como sugestão |
| 14/12/2026 | F7-T07 | Falar as respostas: nova tela ou o que já existe? | Usar o `lib/tts.ts` existente, apontado para `/alfred/voz/falar` (decidido sem pergunta) |
| 14/12/2026 | F7-T10 | Onde compilar a bridge do WhatsApp? O plano diz %APPDATA%\\Alfred\\whatsapp-bridge, mas o canal do OpenJarvis só lê a pasta padrão dele. | Pasta padrão do OpenJarvis (`_DEFAULT_RUNTIME_DIR`), que o script consulta no próprio pacote. Não edita o OpenJarvis (Recomendado, escolhido pelo usuário) |
| 14/12/2026 | F7-T12 | Node.js portátil: de onde vem e qual versão? | Download oficial do nodejs.org, LTS 22.x (22.24.0), com SHA-256 conferido (Recomendado, escolhido pelo usuário) |
| 14/12/2026 | F7-T12 | Criar tag de teste `v0.0.0-teste` para gerar o .exe no CI? | Sim, e apagar a tag e a release depois do aceite (Recomendado, escolhido pelo usuário) |
| 14/12/2026 | F7-T12 | Como publicar a release no repositório público? | Pré-release, enquanto o instalador não for assinado e o SmartScreen avisar (Recomendado, escolhido pelo usuário) |
| 14/12/2026 | F7-T06 | Quais leituras entram na fila offline? | As quatro que usam o navegador (e-mail, agenda, Teams, reunião); as que usam só o motor ou o disco não entram (Recomendado, decisão de código, sem pergunta: o que não precisa de rede não pode ser enfileirado) |
| 14/12/2026 | F7-T08 | Como medir tok/s se a resposta do motor chega inteira, sem streaming? | Vazão da resposta inteira: tokens ÷ tempo do início da requisição até o fim; a latência é o tempo até a primeira resposta do motor (Recomendado, escolhido pelo usuário). Com streaming, a conta continua do primeiro token. |
| 14/12/2026 | F7-T12 | O instalador falha em silêncio (usuário instalou e nada apareceu)? | Corrigir no próprio instalador: passo final visível, código de saída checado com aviso, e log em %LOCALAPPDATA%\Alfred\instalacao.log (Recomendado, correção direta pedida pelo usuário) |
| 14/12/2026 | F7-T06 | Como guardar os avisos da fila? | Na memória do processo, entrega única por `GET /alfred/avisos`; o pedido pendente continua no SQLite e roda depois de um reinício (Recomendado, evita migração nova, que a tarefa não listava) |
| 14/12/2026 | F7-T07 | Rota extra de disponibilidade? | `/alfred/voz/disponivel` diz se a fala e a escuta estão prontas, para a interface saber sem tentar (decidido sem pergunta) |
| 14/12/2026 | FU-T05 | Qual referência visual para o avatar? | Imagem enviada pelo usuário (`docs/design/referencia-avatar.png`): cabeça frontal low-poly com orelhas, olhos, nariz, boca, pescoço e ombros; a telemetria fica comprimida abaixo do avatar na mesma coluna (decisão do usuário) |
| 22/12/2026 | Setup | Base do PR: `main` (regra do CLAUDE.md) ou empilhar cada PR sobre o anterior (roteiro)? | `main`, sem empilhar; tarefa dependente sai da branch anterior e o corpo do PR diz "Depende de #<n> (mergear antes)" (Recomendado, escolhido pelo usuário) |
| 22/12/2026 | Setup | Merge: o CLAUDE.md diz "nunca merge"; o roteiro autoriza o merge com confirmação? | O Claude faz os merges quando o CI estiver verde, sem confirmar cada PR, de baixo para cima (escolhido pelo usuário; o CLAUDE.md foi atualizado) |
| 22/12/2026 | Setup | Estado do plano: "Preliminar" (roteiro, exige EF antes de executar) ou "Aprovado"? | Aprovado, com a EF pendente; o `/executar-plano` não verifica a EF (escolhido pelo usuário) |
| 22/12/2026 | Setup | Modelo de auditoria: criar `bug-hunter` e `logic-auditor` ou reusar os `cacador-*`? | Reusar `cacador-logica` e `cacador-fluxos` (já existem e cobrem o mesmo papel; evita duplicar agentes) |
| 22/12/2026 | Setup | Sub-agente novo além dos existentes? | Auditor de conectores, só leitura, que confere escopo de leitura e vazamento de conteúdo (escolhido pelo usuário) |
| 22/12/2026 | Setup | Bloqueios de Bash além de migrações destrutivas? | Force push e push na `main` continuam bloqueados em qualquer fluxo (regra do roteiro); `rm -rf` também (decidido pelo setup) |
| 22/12/2026 | Setup | Leitura de segredos e sessões: "ler tudo" ou bloqueio? | Bloqueio de leitura e edição de `.env*`, chaves, `playwright-profile/` e `baileys-auth/`, por `security.md` (escolhido pelo usuário) |

## 12. Próximos passos

1. Executar a F7 com `/executar-plano`, começando pela F7-T09 (dependências: hoje o Gemini não funciona na instalação real) e pela F7-T11 (CI no Windows).
2. F2-T04b: desbloqueada, depende da F7-T02.
3. Validar à mão no Windows os passos manuais descritos nos PRs (Outlook, Teams, WhatsApp, Foundry, `scripts\install.ps1`).
