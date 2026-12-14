# Plano de desenvolvimento do Alfred

Executado tarefa a tarefa por `/executar-plano` (Haiku), revisado por `/corrigir-e-revisar` (Sonnet, fase de correção) e fechado por `/validar-e-limpar` (Sonnet). Cada tarefa é autocontida: diz o que fazer, onde mexer e como provar que terminou.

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

- [ ] **F2-T04b** Rótulo do motor em cada resposta · P1 · depende de: F2-T04 · BLOQUEADA: dúvida — o rótulo em cada resposta depende de o OpenJarvis (pacote fixado) repassar o campo `motor` no chat; a resposta de chat atual (`server/routes.py`) não tem esse campo. Desbloqueia quando o OpenJarvis expuser o campo ou quando o usuário escolher outra forma (ex.: o Alfred anexar o motor à resposta pelo próprio roteador).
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

### Fase de correção (FC)

Executada por `/corrigir-e-revisar` (Sonnet), depois de F1 a F6 e antes da fase final. O plano de cada rodada e o registro ficam em `docs/PLANO-CORRECAO.md`.

- [x] **FC-T01** Caça e correção até a rodada limpa · executor: sonnet · depende de: todas as tarefas F1–F6
  - Em cada rodada, `cacador-logica` e `cacador-fluxos` percorrem o código em paralelo, de forma autônoma e independente; a sessão triagem os achados, monta o plano da rodada (`FC-rN-TNN`), corrige com teste de regressão e abre um PR por rodada. Repete até uma rodada em que os dois respondem `SEM ACHADOS`.
  - Arquivos: `docs/PLANO-CORRECAO.md`, e o que cada correção tocar em `src/alfred/`, `frontend/src/` e `tests/`.
  - Aceite: última rodada registrada como limpa (ambos sem achados); `uv run pytest`, `npm --prefix frontend test`, ruff e mypy passam; nenhuma tarefa `FC-*` aberta além das `BLOQUEADA` listadas no relatório.

### Fase final: validação e limpeza (`executor: sonnet`)

Executada por `/validar-e-limpar`. Todas dependem de todas as tarefas F1 a F6 e da FC-T01.

- [ ] **FV-T01** Validação inicial (linha de base) · executor: sonnet · depende de: FC-T01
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

## 6. Sugestões fora do escopo

- (F1-T04) O frontend copiado do OpenJarvis traz telemetria: `posthog-js` e `src/lib/analytics.ts`, com tela de opt-in (`OptInModal`). Para o Alfred, que trata dados pessoais e corporativos, convém decidir entre remover, desligar por padrão ou manter. Decisão pendente: pergunta a fazer na F1-T05, que já mexe em textos e tela.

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

## 12. Próximos passos

1. F2-T04b: continua bloqueada até o OpenJarvis expor o campo `motor` no chat ou o usuário escolher outra forma.
2. Ligar ao `app.py` o que já tem backend e testes: resumos, agendador, briefing diário, telemetria, fala e escuta (ver as notas "Pendente" de F6-T01 a F6-T08).
3. Validar à mão no Windows os passos manuais descritos nos PRs (Outlook, Teams, WhatsApp, Foundry, `scripts\install.ps1`).