# Plano de desenvolvimento — Jarbas

> Executado tarefa por tarefa por `/executar-plano` (Haiku) e fechado por `/validar-e-limpar` (Sonnet). Cada tarefa é autocontida: o que fazer, onde mexer e como provar que terminou. Tarefas que dependem de uma decisão trazem a **Pergunta** pronta para a caixa de perguntas.

## 1. Objetivo e escopo

**Objetivo:** lançar o MVP do Jarbas, um assistente pessoal em pt-BR para Windows que recebe comandos por texto ou voz, aparece como um rosto em rede neural e executa automações recorrentes com o Claude, usando o Gemini gratuito como motor reserva e uma IA local (Qwen3 4B pelo Foundry Local, da Microsoft), rodando no próprio PC, como último recurso offline.

**Dentro do escopo:**
- Núcleo: app desktop PySide6 com chat de texto usando o Claude (Agent SDK).
- Rosto em rede neural: nós e conexões luminosos formando um rosto que pulsa e mexe a boca quando o Jarbas fala.
- Motor reserva Gemini (API gratuita do AI Studio), com troca automática quando o Claude esgota ou por escolha nas configurações, com os mesmos poderes do Claude.
- Motor local ("IA local") rodando no PC pelo Foundry Local, modelo padrão `qwen3-4b` (desde F9-T13; antes era o Gemma 4 pelo Ollama, bloqueado na rede do notebook): último recurso do modo `auto` (Claude → Gemini → IA local) e opção de motor único nas configurações. Funciona offline e não envia dados para fora do PC; tem os mesmos poderes e as mesmas restrições dos outros motores.
- Voz: fala→texto com Whisper local, texto→fala, tabela de comandos de voz.
- Widgets e apps: relógio, calculadora, pomodoro, editor Markdown, terminal.
- Automações agendadas pelo agendador interno.
- Mapeamento de ações (histórico do Jarbas, apps e janelas, arquivos e pastas, navegador), coletado só quando o usuário liga, com sugestões de automação sob pedido.

**Fora do escopo:** macOS e Linux.

**Fora do escopo por não ter sido pedido** (só entram com nova decisão): WhatsApp, Instagram, Meta Ads, PayPal, postagem em redes sociais, controle pelo celular, execução em VPS. Outros LLMs locais (Qwen, Llama) entraram com a F9, escolhidos por medição.

## 2. Premissas e restrições

- **Prazo:** sem prazo fixo. **Equipe:** 1 pessoa (solo). Estimativas: [PREENCHER].
- **Stack:** Python + uv, PySide6/Qt (QML), Claude Agent SDK, `google-genai`, `httpx` (API compatível com a OpenAI do Foundry Local), SQLite, pytest + pytest-qt, Ruff, mypy, PyInstaller.
- **Sistema-alvo:** Windows. Desenvolvimento com o Claude Code rodando localmente no Windows.
- **Dependências externas:** conta do Claude (Agent SDK) e chave gratuita do Google AI Studio para o Gemini, ambas em variáveis de ambiente. Opcional: Foundry Local instalado no PC (`winget install Microsoft.FoundryLocal`) com o modelo baixado (`foundry model download qwen3-4b`); sem ele, o motor local fica indisponível e o Jarbas segue com os outros dois.
- **Restrições:** local e offline primeiro; script antes de LLM; voz nunca vira shell; spec antes do código (`specs/`). Veja `.claude/rules/security.md`.

## 3. Arquitetura e decisões técnicas

```mermaid
flowchart TB
    U[Usuário] -->|texto| UI[Janela PySide6<br/>chat + rosto em rede neural]
    U -->|voz| MIC[Microfone<br/>push-to-talk]
    MIC --> STT[Whisper local]
    STT --> VC{Tabela de comandos de voz}
    VC -->|ação conhecida| TOOLS
    VC -->|conversa| ROUTER
    UI --> ROUTER[EngineRouter<br/>claude / gemini / gemma / auto]
    ROUTER -->|principal| CLAUDE[ClaudeEngine<br/>Agent SDK]
    ROUTER -->|reserva: limite ou escolha| GEMINI[GeminiEngine<br/>google-genai]
    CLAUDE -->|MCP em processo| TOOLS[Registro de ferramentas<br/>lista fechada]
    GEMINI -->|function calling| TOOLS
    ROUTER -->|último recurso: offline ou escolha| GEMMA[LocalEngine<br/>Foundry Local · qwen3-4b]
    GEMMA -->|tool calling| TOOLS
    TOOLS --> FS[Arquivos em pastas permitidas]
    TOOLS --> SCRIPTS[Scripts registrados]
    TOOLS --> WID[Widgets e apps]
    ROUTER --> TTS[Texto→fala] --> FACE[Rosto: amplitude da fala]
    SCHED[Agendador interno] --> AUTO[Automações] --> ROUTER
    OBS[Coletores do mapeamento<br/>só com observação ligada] --> DB[(SQLite local)]
    AUTO --> DB
    DB --> AGG[Agregador: resumo sem dados sensíveis] --> ROUTER
```

**Decisões tomadas na concepção:** veja a seção 7, "Decisões tomadas".

**Decisões em aberto** (o usuário decide pela caixa de perguntas, na tarefa indicada):

| Decisão | Tarefa |
|---|---|
| Persona do Jarbas | F1-T02 |
| Autenticação do Claude Agent SDK (chave de API ou login da assinatura) | F1-T05 |
| Integração asyncio + Qt | F1-T06 |
| Técnica de desenho do rosto | F2-T02 |
| Claude usa só o registro do Jarbas ou também ferramentas nativas do Claude Code | F3-T04 |
| Modelo do Gemini no plano gratuito | F3-T05 |
| Ativação da voz (push-to-talk ou palavra de ativação) | F4-T02 |
| Biblioteca de fala→texto | F4-T03 |
| Biblioteca de texto→fala | F4-T04 |
| Shell do terminal embutido | F5-T07 |
| Biblioteca do agendador e uso do Agendador do Windows | F6-T04 |
| Automação de exemplo | F6-T06 |
| Retenção dos eventos do mapeamento | F7-T01 |
| Método de coleta do navegador | F7-T06 |

## 4. Fases e marcos

| Fase | Objetivo | Entregável | Critério de aceite da fase | Estimativa |
|---|---|---|---|---|
| F1 Fundação | Algo que roda de ponta a ponta | Janela com chat de texto respondendo pelo Claude, configuração, SQLite, build .exe | `uv run jarbas` abre a janela e responde; testes, lint e tipos passam | [PREENCHER] |
| F2 Rosto | Interface com o rosto em rede neural | Rosto animado reagindo ao chat | Estados idle/thinking/speaking testados | [PREENCHER] |
| F3 Motores | Ferramentas e motores reserva | Registro de ferramentas, Gemini, Gemma local, troca automática | Testes simulando limite do Claude trocam para o Gemini e, com o Gemini esgotado, para o Gemma, com as mesmas ferramentas | [PREENCHER] |
| F4 Voz | Conversa por voz | Push-to-talk, Whisper, fala, comandos de voz | Fluxo falar→responder→falar testado com dados sintéticos | [PREENCHER] |
| F5 Widgets | Widgets e apps | Relógio, calculadora, pomodoro, editor Markdown, terminal | Cada widget abre, funciona e fecha por clique e por voz | [PREENCHER] |
| F6 Automações | Tarefas recorrentes | Agendador interno, runner, interface | Automação agendada roda e registra log; execuções perdidas são recuperadas | [PREENCHER] |
| F7 Mapeamento | Sugerir automações | Observação sob demanda, coletores, sugestões | Sugestões geradas a partir de resumo sem dados sensíveis | [PREENCHER] |
| F8 Controle do PC | Usar o PC e os apps de escritório a pedido | Teclado e mouse, arquivos e sites, Outlook, Teams, WhatsApp, resumos de mensagens | Cada ferramenta testada com backend simulado e confirmação nos três motores; checagem manual no Windows | [PREENCHER] |
| F9 Modo offline acelerado | Online com Claude, offline rápido com IA local | Modos online/offline, comandos fixos no texto, motor local otimizado, medição de modelos | IA local responde no notebook de referência (i5-1145G7, 16 GB, sem GPU dedicada) com tempos e acerto registrados | [PREENCHER] |
| FV Validação e limpeza | Projeto limpo e validado | PR do Sonnet com inventário | Validação final igual ou melhor que a linha de base | [PREENCHER] |

## 5. Backlog por fase

Formato: `ID` — descrição · prioridade · estimativa · dependências. Verificação padrão de toda tarefa: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest`.

### F1 — Fundação

- [x] **F1-T01** — Criar o projeto Python com uv · P0 · [PREENCHER] · deps: —
  - Arquivos: `pyproject.toml`, `uv.lock`, `src/jarbas/__init__.py`, `src/jarbas/__main__.py`, `tests/test_smoke.py`.
  - Fazer: layout `src/`, Python `>=3.12`, entry point `jarbas = "jarbas.__main__:main"` com `--version`; dependências de dev: pytest, pytest-qt, ruff, mypy; configurar Ruff (lint + format), mypy (strict em `src/`) e pytest (marcadores `windows` e `model`) no `pyproject.toml`.
  - Aceite: `uv run jarbas --version` imprime a versão; verificação padrão passa.
- [x] **F1-T02** — Criar a base de specs · P0 · [PREENCHER] · deps: —
  - Arquivos: `specs/constitution.md`, `specs/context.md`, `specs/glossary.md`, `tests/test_specs.py`.
  - Fazer: `constitution.md` com as regras invioláveis do `CLAUDE.md`; `context.md` com persona, idioma e tom; `glossary.md` com termos (motor, ferramenta, lista fechada, observação, automação).
  - **Pergunta (F1-T02):** qual persona o Jarbas deve ter? Opções: "Mordomo formal em pt-BR, respostas de 1 a 3 frases (Recomendado: é a persona do vídeo de referência e mantém respostas curtas e baratas)"; "Assistente informal e bem-humorado"; "Técnico e direto, sem personalidade".
  - Aceite: `uv run pytest tests/test_specs.py` confere que os três arquivos existem e não estão vazios.
- [x] **F1-T03** — Configuração do usuário e diretório de dados · P0 · [PREENCHER] · deps: F1-T01
  - Arquivos: `src/jarbas/config.py`, `tests/test_config.py`.
  - Fazer: diretório de dados via `platformdirs` (`user_data_dir("Jarbas", appauthor=False)`), arquivo `config.toml` (ler com `tomllib`, gravar com `tomli-w`) com: `engine` (`claude` | `gemini` | `auto`, padrão `auto`), `allowed_folders` (lista, padrão vazia), `low_power` (bool). O caminho de dados pode ser injetado para testes.
  - Aceite: testes com `tmp_path` cobrem criação do padrão, leitura e gravação.
- [x] **F1-T04** — Interface comum de motores e motor falso · P0 · [PREENCHER] · deps: F1-T01
  - Arquivos: `src/jarbas/engines/base.py`, `src/jarbas/engines/fake.py`, `tests/engines/test_base.py`.
  - Fazer: `Engine` (Protocol) com `async def reply(messages, tools) -> AsyncIterator[EngineEvent]` (texto parcial, chamada de ferramenta, fim); exceções `EngineQuotaExceeded` e `EngineUnavailable`; `FakeEngine` configurável para respostas e erros.
  - Aceite: testes do `FakeEngine` respondendo e levantando `EngineQuotaExceeded`.
- [x] **F1-T05** — `ClaudeEngine` com o Claude Agent SDK · P0 · [PREENCHER] · deps: F1-T03, F1-T04
  - Arquivos: `src/jarbas/engines/claude.py`, `tests/engines/test_claude.py`.
  - Fazer: implementar `Engine` com o pacote `claude-agent-sdk`; converter erros de limite/cota do SDK em `EngineQuotaExceeded`; persona lida de `specs/context.md` como system prompt.
  - **Pergunta (F1-T05):** como o Agent SDK se autentica? Opções: "Chave de API em `ANTHROPIC_API_KEY` (Recomendado: forma documentada para apps com o SDK; cobrança por uso separada da assinatura)"; "Login da assinatura do Claude Code (sem custo extra; confira antes se os termos da Anthropic permitem esse uso)".
  - Aceite: testes com o SDK simulado (mock) cobrem resposta em streaming e conversão do erro de limite. Sem chamada real.
- [x] **F1-T06** — Janela principal com chat de texto · P0 · [PREENCHER] · deps: F1-T03, F1-T04
  - Arquivos: `src/jarbas/app.py`, `src/jarbas/ui/main_window.py`, `src/jarbas/ui/qml/Main.qml`, `tests/ui/test_chat.py`.
  - Fazer: janela PySide6 com histórico de mensagens, campo de texto e botão enviar; resposta em streaming do motor sem bloquear a interface; `uv run jarbas` abre a janela usando o motor configurado.
  - **Pergunta (F1-T06):** como integrar asyncio ao Qt? Opções: "`PySide6.QtAsyncio` (Recomendado: oficial do PySide6, sem dependência extra)"; "`qasync` (biblioteca externa madura e muito usada)".
  - Aceite: teste pytest-qt (offscreen) digita uma mensagem, envia e vê a resposta do `FakeEngine` no histórico.
- [x] **F1-T07** — SQLite com migrações reversíveis e histórico do chat · P1 · [PREENCHER] · deps: F1-T03
  - Arquivos: `src/jarbas/storage/db.py`, `src/jarbas/storage/migrations/0001_init.py`, `tests/storage/test_migrations.py`.
  - Fazer: executor de migrações numeradas com `up` e `down` e tabela de versão; migração 0001 com `conversations` e `messages`; histórico do chat salvo no banco do diretório de dados.
  - Aceite: teste aplica e desfaz todas as migrações num banco em `tmp_path`; mensagem enviada aparece no banco.
- [x] **F1-T08** — Empacotamento com PyInstaller · P1 · [PREENCHER] · deps: F1-T06
  - Arquivos: `jarbas.spec`, `tests/test_build.py` (marcado `windows`).
  - Fazer: spec do PyInstaller incluindo QML e assets; sem segredos embutidos.
  - Aceite (Windows): `uv run pyinstaller jarbas.spec --noconfirm` gera `dist/jarbas/jarbas.exe`, e `dist/jarbas/jarbas.exe --version` imprime a versão.
- [x] **F1-T09** — Opção de iniciar com o Windows · P2 · [PREENCHER] · deps: F1-T08
  - Arquivos: `src/jarbas/startup.py`, `tests/test_startup.py`.
  - Fazer: opção nas configurações, desligada por padrão, que cria/remove um atalho na pasta Inicializar do usuário (sem registro do Windows). A pasta é injetável para teste.
  - Aceite: teste com pasta em `tmp_path` cria e remove o atalho.

### F2 — Rosto em rede neural

- [x] **F2-T01** — Spec do rosto em rede neural · P0 · [PREENCHER] · deps: F1-T02
  - Arquivos: `specs/features/neural-face/spec.md` (via `/nova-spec`).
  - Fazer: definir aparência (nós e conexões luminosos formando olhos, boca e contorno), estados `idle`, `thinking`, `speaking`, entrada de amplitude (0 a 1), número de nós no modo normal e no modo leve.
  - Aceite: spec com critérios AC numerados e seção de desempenho.
- [x] **F2-T02** — Componente do rosto (estático) · P0 · [PREENCHER] · deps: F2-T01, F1-T06
  - Arquivos: `src/jarbas/ui/face/`, `src/jarbas/ui/qml/NeuralFace.qml`, `tests/ui/test_face.py`.
  - Fazer: gerar o grafo de nós a partir de pontos-guia do rosto e desenhar nós e conexões.
  - **Pergunta (F2-T02):** com que técnica desenhar o rosto? Opções: "QtQuick Shapes/Canvas (Recomendado: mais simples, sem shaders, suficiente para algumas centenas de nós)"; "ShaderEffect/OpenGL (visual mais rico e brilho real, bem mais difícil)"; "QtQuick3D (rosto em profundidade, mais pesado)".
  - Aceite: teste pytest-qt carrega o componente offscreen sem erros de QML e com o número de nós da spec.
- [x] **F2-T03** — Animações por estado e boca pela amplitude · P0 · [PREENCHER] · deps: F2-T02
  - Arquivos: `src/jarbas/ui/face/`, `src/jarbas/ui/qml/NeuralFace.qml`, `tests/ui/test_face_states.py`.
  - Fazer: `idle` (pulso lento), `thinking` (ondas pelas conexões), `speaking` (abertura da boca segue a amplitude).
  - Aceite: teste muda estado e amplitude e confere as propriedades dos nós da boca.
- [x] **F2-T04** — Rosto reagindo ao chat · P1 · [PREENCHER] · deps: F2-T03
  - Arquivos: `src/jarbas/ui/main_window.py`, `tests/ui/test_face_chat.py`.
  - Fazer: enviar mensagem → `thinking`; resposta chegando → `speaking`; fim → `idle`.
  - Aceite: teste pytest-qt com `FakeEngine` verifica a sequência de estados.
- [x] **F2-T05** — Modo leve para PC intermediário · P2 · [PREENCHER] · deps: F2-T03
  - Arquivos: `src/jarbas/ui/face/`, `tests/ui/test_face_low_power.py`.
  - Fazer: `low_power` da configuração reduz nós e taxa de quadros conforme a spec.
  - Aceite: teste confere menos nós com `low_power = true`.

### F3 — Ferramentas e motores reserva

- [x] **F3-T01** — Registro de ferramentas (lista fechada) · P0 · [PREENCHER] · deps: F1-T03
  - Arquivos: `src/jarbas/tools/registry.py`, `src/jarbas/tools/basic.py`, `tests/tools/test_registry.py`.
  - Fazer: decorador que registra função com nome, descrição e esquema de parâmetros gerado das anotações de tipo; validação de argumentos; ferramentas `get_time` e `open_app` (só apps listados na configuração).
  - Aceite: testes cobrem registro, geração do esquema, argumento inválido rejeitado e ferramenta desconhecida rejeitada.
- [x] **F3-T02** — Ferramentas de arquivo com escopo · P0 · [PREENCHER] · deps: F3-T01
  - Arquivos: `src/jarbas/tools/files.py`, `tests/tools/test_files.py`.
  - Fazer: `list_dir`, `read_file`, `write_file` só dentro de `allowed_folders` (`Path.resolve()` antes de conferir).
  - Aceite: testes cobrem uso válido, `..`, links simbólicos e caminho absoluto fora das pastas permitidas.
- [x] **F3-T03** — Executar scripts registrados · P0 · [PREENCHER] · deps: F3-T01
  - Arquivos: `src/jarbas/tools/scripts.py`, `tests/tools/test_scripts.py`.
  - Fazer: `run_script(name, args)` executa só scripts cadastrados na configuração, com `subprocess` sem `shell=True`, tempo limite e saída capturada.
  - Aceite: testes cobrem script cadastrado, nome desconhecido rejeitado e argumentos com metacaracteres de shell tratados como texto.
- [x] **F3-T04** — Ferramentas do Jarbas no Claude (MCP em processo) · P0 · [PREENCHER] · deps: F3-T01, F1-T05
  - Arquivos: `src/jarbas/engines/claude.py`, `tests/engines/test_claude_tools.py`.
  - Fazer: expor o registro ao Claude como servidor MCP em processo do Agent SDK.
  - **Pergunta (F3-T04):** o Claude usa só as ferramentas do Jarbas? Opções: "Só o registro do Jarbas (Recomendado: mesmos poderes e mesmas restrições do Gemini, como decidido)"; "Registro do Jarbas + ferramentas nativas do Claude Code (Bash, Edit): mais poder, mas quebra a igualdade entre os motores e a lista fechada".
  - Aceite: teste com SDK simulado confere que as opções do cliente trazem o servidor MCP e que as ferramentas permitidas são exatamente as do registro.
- [x] **F3-T05** — `GeminiEngine` com function calling · P0 · [PREENCHER] · deps: F3-T01, F1-T04
  - Arquivos: `src/jarbas/engines/gemini.py`, `tests/engines/test_gemini.py`.
  - Fazer: implementar `Engine` com `google-genai`, chave em `GEMINI_API_KEY`; converter o registro em declarações de função; laço de chamada de ferramenta; erro de cota (HTTP 429) vira `EngineQuotaExceeded`.
  - **Pergunta (F3-T05):** qual modelo do Gemini usar? Opções montadas na hora a partir dos modelos que o plano gratuito do Google AI Studio oferece naquele momento (confira a documentação do Google; não fixe nome de memória), com o mais capaz do plano gratuito recomendado.
  - Aceite: testes com cliente simulado cobrem resposta, chamada de ferramenta e erro de cota. Sem chamada real.
- [x] **F3-T06** — Roteador de motores com troca automática · P0 · [PREENCHER] · deps: F3-T05, F1-T05
  - Arquivos: `src/jarbas/engines/router.py`, `tests/engines/test_router.py`.
  - Fazer: modos `claude`, `gemini` e `auto`; em `auto`, `EngineQuotaExceeded` do Claude troca para o Gemini e tenta o Claude de novo após um intervalo configurável; o histórico da conversa passa para o motor ativo.
  - Aceite: testes com `FakeEngine` cobrem os três modos, a troca, a volta ao Claude e o caso de os dois estarem esgotados (mensagem clara ao usuário).
- [x] **F3-T07** — Motor ativo na interface · P1 · [PREENCHER] · deps: F3-T06, F1-T06
- [x] **F3-T08** — `GemmaEngine` local pelo Ollama · P0 · [PREENCHER] · deps: F3-T01, F1-T04
  - Arquivos: `src/jarbas/engines/gemma.py`, `src/jarbas/config.py`, `tests/engines/test_gemma.py`, `tests/test_config.py`.
  - Fazer: implementar `Engine` com o pacote `ollama` (cliente assíncrono), falando só com o Ollama em `localhost`; converter o registro de ferramentas no formato de ferramentas do Ollama; laço de chamada de ferramenta; persona de `specs/context.md` como system prompt. Ollama fora do ar, modelo não baixado ou modelo sem suporte a ferramentas viram `EngineUnavailable`, com mensagem em pt-BR dizendo o que fazer (ex.: "rode `ollama pull gemma4:e4b`"). Na configuração: `engine` passa a aceitar `gemma`; novas chaves `gemma_model` (padrão `gemma4:e4b`; aceita qualquer tag do Ollama, como `gemma4:e2b`, `gemma4:26b`, `gemma4:31b`) e `ollama_url` (padrão `http://localhost:11434`; endereço que não seja `localhost`/`127.0.0.1` é rejeitado, para os dados não saírem do PC). Confira os nomes das tags na biblioteca do Ollama ao implementar; não fixe de memória.
  - Aceite: testes com cliente simulado cobrem resposta em streaming, chamada de ferramenta, Ollama fora do ar e modelo ausente (`EngineUnavailable`), além de `engine = "gemma"`, `gemma_model` padrão e `ollama_url` remoto rejeitado na configuração. Sem Ollama real.
- [x] **F3-T06** — Roteador de motores com troca automática · P0 · [PREENCHER] · deps: F3-T05, F3-T08, F1-T05
  - Arquivos: `src/jarbas/engines/router.py`, `tests/engines/test_router.py`.
  - Fazer: modos `claude`, `gemini`, `gemma` e `auto`; em `auto`, a ordem é Claude → Gemini → Gemma: `EngineQuotaExceeded` ou `EngineUnavailable` de um motor passa para o próximo, e o roteador tenta o Claude de novo após um intervalo configurável; o histórico da conversa passa para o motor ativo.
  - Aceite: testes com `FakeEngine` cobrem os quatro modos, a troca Claude → Gemini, a troca Gemini → Gemma (Gemini esgotado ou sem chave), a volta ao Claude e o caso de os três estarem indisponíveis (mensagem clara ao usuário).
- [x] **F3-T07** — Motor ativo na interface · P1 · [PREENCHER] · deps: F3-T06, F1-T06
  - Arquivos: `src/jarbas/ui/`, `tests/ui/test_engine_indicator.py`.
  - Fazer: indicador do motor ativo (Claude, Gemini ou Gemma local); seleção de modo e do modelo do Gemma nas configurações; aviso quando houver troca automática, dizendo que o Gemma local tende a responder pior e mais devagar.
  - Aceite: teste pytest-qt simula a troca e confere indicador e aviso.
- [x] **F3-T09** — Ligar e desligar o Claude · P1 · [PREENCHER] · deps: F3-T06, F3-T07 (pedido do usuário: rede da empresa bloqueia `api.anthropic.com`)
  - Arquivos: `specs/features/claude-toggle/spec.md`, `src/jarbas/config.py`, `src/jarbas/engines/router.py`, `src/jarbas/ui/chat.py`, `src/jarbas/ui/qml/SettingsDialog.qml`, `src/jarbas/ui/qml/Composer.qml`, `src/jarbas/app.py`, `tests/test_config.py`, `tests/engines/test_router.py`, `tests/ui/test_claude_toggle.py`, `tests/test_app_wiring.py`.
  - Fazer: `claude_enabled` no `config.toml` (padrão ligado); interruptor "Usar o Claude" nas Configurações; desligado, o roteador nunca chama o Claude (automático segue Gemini → Gemma), o seletor esconde o Claude e o modo `claude` passa para `auto`.
  - Aceite: AC001 a AC005 da spec `claude-toggle`.

### F4 — Voz

- [x] **F4-T01** — Spec da voz e tabela de comandos · P0 · [PREENCHER] · deps: F1-T02
  - Arquivos: `specs/features/voice/spec.md` (via `/nova-spec`).
  - Fazer: fluxo de ativação, transcrição, comandos de voz (frase → ação da lista fechada), resposta falada, confirmações para ações irreversíveis.
  - Aceite: spec com critérios AC e tabela inicial de comandos.
- [x] **F4-T02** — Captura do microfone · P0 · [PREENCHER] · deps: F4-T01, F1-T06
  - Arquivos: `src/jarbas/voice/capture.py`, `tests/voice/test_capture.py`.
  - Fazer: captura com `sounddevice`, emissão de amplitude, botão e atalho de teclado.
  - **Pergunta (F4-T02):** como ativar a escuta? Opções: "Push-to-talk por botão/atalho (Recomendado: sem escuta contínua, menos CPU e mais privacidade)"; "Palavra de ativação 'Jarbas' (escuta contínua, mais CPU, exige detector de palavra)".
  - Aceite: teste com fluxo de entrada simulado produz o buffer de áudio e a amplitude.
- [x] **F4-T03** — Fala→texto com Whisper local · P0 · [PREENCHER] · deps: F4-T02
  - Arquivos: `src/jarbas/voice/stt.py`, `tests/voice/test_stt.py`, `tests/fixtures/`.
  - Fazer: transcrição em pt-BR fora da thread da interface; modelo configurável, baixado de forma explícita para `models/` (fora do git), nunca no teste padrão.
  - **Pergunta (F4-T03):** qual biblioteca de Whisper? Opções: "faster-whisper (Recomendado: rápido em CPU, instalação simples com pip)"; "pywhispercpp / whisper.cpp (muito leve, modelos GGML como no vídeo)"; "openai-whisper (referência original, exige PyTorch e é pesado)".
  - Aceite: teste unitário com transcritor simulado; teste de integração marcado `model` transcreve um áudio curto de `tests/fixtures/`.
- [x] **F4-T04** — Texto→fala local · P0 · [PREENCHER] · deps: F4-T01
  - Arquivos: `src/jarbas/voice/tts.py`, `tests/voice/test_tts.py`.
  - Fazer: falar a resposta fora da thread da interface e emitir a amplitude para o rosto.
  - **Pergunta (F4-T04):** qual mecanismo de voz? Opções: "Vozes do Windows via pyttsx3 (Recomendado: offline, já vem no Windows; a voz pt-BR depende das vozes instaladas)"; "Piper (offline, voz neural mais natural, baixa um modelo)"; "edge-tts (voz muito boa, mas online: contraria o local primeiro)".
  - Aceite: teste com backend simulado confere fala e emissão de amplitude.
- [x] **F4-T05** — Comandos de voz na lista fechada · P0 · [PREENCHER] · deps: F4-T03, F3-T01
  - Arquivos: `src/jarbas/voice/commands.py`, `tests/voice/test_commands.py`.
  - Fazer: frases da tabela da spec acionam ferramentas do registro sem passar pelo motor (script antes de LLM); o resto vai ao motor como conversa; nada transcrito vira comando de shell.
  - Aceite: testes cobrem "que horas são" → `get_time` sem motor, frase desconhecida → motor, e texto com comando de shell nunca chegando a `subprocess`.
- [x] **F4-T06** — Conversa completa por voz · P1 · [PREENCHER] · deps: F4-T04, F4-T05, F2-T04
  - Arquivos: `src/jarbas/ui/main_window.py`, `tests/ui/test_voice_flow.py`.
  - Fazer: falar → transcrever → responder → falar, com o rosto em `speaking` seguindo a amplitude.
  - Aceite: teste pytest-qt com captura, transcritor, motor e voz simulados confere a sequência completa.
- [x] **F4-T07** — Palavra de ativação "Jarbas" e pendências da voz · P1 · [PREENCHER] · deps: F4-T06
  - Arquivos: `src/jarbas/voice/wake_word.py`, `src/jarbas/config.py`, `src/jarbas/voice/capture.py`, `src/jarbas/ui/chat.py`, `src/jarbas/ui/qml/Main.qml`, `src/jarbas/app.py`, `tests/voice/test_wake_word.py`, `tests/voice/test_wake_word_model.py`, `tests/fixtures/`.
  - Fazer: modo mãos livres opcional (`voice_activation = "wake_word"`) com Vosk e gramática fechada, indicador visível de microfone aberto; atalho de push-to-talk configurável (`talk_key`, F1 a F12); botões Sim e Não na tela para a confirmação pedida por voz; áudios de teste para as integrações marcadas `model`.
  - Aceite: AC013 e AC014 da spec de voz; testes `model` do Whisper e do Vosk passam com os modelos baixados.
- [x] **F4-T08** — Vozes Piper escolhidas nas configurações · P1 · [PREENCHER] · deps: F4-T04, F3-T05
  - Arquivos: `src/jarbas/voice/piper_voices.py`, `src/jarbas/voice/tts.py`, `src/jarbas/config.py`, `src/jarbas/ui/voice_settings.py`, `src/jarbas/ui/qml/Main.qml`, `src/jarbas/app.py`, `jarbas.spec`, `pyproject.toml`, `tests/voice/test_piper_voices.py`, `tests/voice/test_piper_model.py`, `tests/voice/test_tts.py`, `tests/ui/test_voice_settings.py`, `tests/test_config.py`.
  - Fazer: as quatro vozes Piper pt-BR (faber, cadu, jeff, edresson) e a voz do Windows escolhíveis na tela de configurações (`tts_voice`, padrão faber); botão "Baixar" com revisão fixa e SHA-256 conferido; botão "Ouvir"; voz do Windows como reserva enquanto a Piper não foi baixada; boca do rosto pelo volume do áudio Piper; crédito da voz CC BY 4.0 na tela.
  - Aceite: AC015 e AC016 da spec de voz.

### F5 — Widgets e apps

- [x] **F5-T01** — Spec do painel de widgets e apps · P0 · [PREENCHER] · deps: F1-T02
  - Arquivos: `specs/widgets/panel/spec.md` e uma spec curta por widget (via `/nova-spec`).
  - Aceite: specs com critérios AC.
- [x] **F5-T02** — Painel de widgets · P0 · [PREENCHER] · deps: F5-T01, F1-T06, F1-T07
  - Arquivos: `src/jarbas/widgets/base.py`, `src/jarbas/widgets/panel.py`, `tests/widgets/test_panel.py`.
  - Fazer: abrir, fechar e posicionar widgets; posições salvas no SQLite (nova migração).
  - Aceite: teste abre, fecha e restaura a posição de um widget de teste.
- [x] **F5-T03** — Relógio · P1 · [PREENCHER] · deps: F5-T02 · Arquivos: `src/jarbas/widgets/clock.py`, `tests/widgets/test_clock.py` · Aceite: com relógio simulado, mostra a hora certa.
- [x] **F5-T04** — Calculadora · P1 · [PREENCHER] · deps: F5-T02 · Arquivos: `src/jarbas/widgets/calculator.py`, `tests/widgets/test_calculator.py` · Fazer: avaliação por parser próprio ou `ast` restrito, nunca `eval` · Aceite: testes de operações e de expressão maliciosa rejeitada.
- [x] **F5-T05** — Pomodoro · P1 · [PREENCHER] · deps: F5-T02 · Arquivos: `src/jarbas/widgets/pomodoro.py`, `tests/widgets/test_pomodoro.py` · Fazer: ciclos configuráveis, aviso falado ao fim, histórico no SQLite · Aceite: com relógio simulado, ciclo completo registrado.
- [x] **F5-T06** — Editor Markdown · P1 · [PREENCHER] · deps: F5-T02, F3-T02 · Arquivos: `src/jarbas/widgets/markdown_editor.py`, `tests/widgets/test_markdown_editor.py` · Fazer: editar e pré-visualizar `.md` só em pastas permitidas · Aceite: abre, edita e salva em `tmp_path` permitido; recusa pasta não permitida.
- [x] **F5-T07** — Terminal embutido · P2 · [PREENCHER] · deps: F5-T02
  - Arquivos: `src/jarbas/widgets/terminal.py`, `tests/widgets/test_terminal.py`.
  - Fazer: terminal só para o usuário digitar; voz e motores não escrevem nele.
  - **Pergunta (F5-T07):** qual shell? Opções: "PowerShell (Recomendado: padrão atual do Windows)"; "cmd (mais simples, menos recursos)".
  - Aceite: teste confere que nenhuma ferramenta do registro tem acesso ao terminal e que a entrada digitada chega ao processo do shell (marcado `windows`).
- [x] **F5-T08** — Widgets por voz · P1 · [PREENCHER] · deps: F5-T02, F4-T05
  - Arquivos: `src/jarbas/voice/commands.py`, `tests/voice/test_widget_commands.py`.
  - Fazer: "abra o pomodoro", "feche todos os widgets" e equivalentes como ferramentas do registro.
  - Aceite: testes com transcrição simulada abrem e fecham widgets.

Pendências para a F5 funcionar de ponta a ponta (relato do `/executar-plano` ao fechar F5-T08): até F5-T08 os widgets têm só a lógica testada, sem tela e sem ligação no app.

- [x] **F5-T09** — Ligar o painel e os widgets no app · P0 · [PREENCHER] · deps: F5-T08, F4-T06
  - Arquivos: `src/jarbas/app.py`, `src/jarbas/voice/commands.py`, `src/jarbas/tools/widgets.py`, `src/jarbas/widgets/pomodoro.py`, `tests/test_app_widgets.py`.
  - Fazer: `app.py` cria um único `WidgetPanel` com o banco do usuário e o passa a `build_registry`, que chama `build_widget_tools` (o mesmo registro serve à voz e aos três motores); o `announce` do pomodoro chama o `Speaker` existente, fora da thread da interface; as ferramentas de `UI_TOOLS`, quando chamadas fora da thread da interface (motor rodando em outra thread ou em `asyncio.to_thread`), passam para a thread da interface por sinal Qt ou `QMetaObject.invokeMethod` com conexão em fila, e o resultado volta a quem chamou.
  - Aceite: teste pytest-qt com o app montado (motor, voz e banco simulados, banco em `tmp_path`) confere que "abre o pomodoro" e "feche todos os widgets" mudam o painel; teste chama `open_widget` de uma thread de trabalho e confere que o painel só é alterado na thread da interface; teste confere que o fim de uma etapa do pomodoro gera uma fala no `Speaker` simulado (AC002 da spec do pomodoro).
- [x] **F5-T10** — Tela do painel em QML · P0 · [PREENCHER] · deps: F5-T09
  - Arquivos: `src/jarbas/ui/qml/WidgetPanel.qml`, `src/jarbas/ui/qml/Main.qml`, `src/jarbas/ui/widget_panel.py` (ponte Python↔QML, se preciso), `tests/ui/test_widget_panel_ui.py`.
  - Fazer: lista de widgets para abrir por clique; cartões com botão de fechar e arrasto pelo título; posição gravada no SQLite ao soltar, pelo `WidgetPanel` existente; posição fora da área visível ajustada.
  - Aceite: teste pytest-qt offscreen cobre, pela tela, AC001 a AC006 da spec do painel: clicar na lista abre, clicar em fechar fecha, arrastar grava e um painel novo no mesmo banco restaura a posição.
- [x] **F5-T11** — Tela de cada widget · P1 · [PREENCHER] · deps: F5-T10
  - Arquivos: `src/jarbas/ui/qml/widgets/ClockWidget.qml`, `CalculatorWidget.qml`, `PomodoroWidget.qml`, `MarkdownEditorWidget.qml`, `TerminalWidget.qml`, as pontes necessárias em `src/jarbas/widgets/`, `tests/ui/test_widget_views.py`.
  - Fazer: relógio mostra a hora; calculadora com campo de expressão, Enter calcula e mostra o resultado ou o erro; pomodoro com tempo restante, etapa atual e botões iniciar, pausar, retomar e reiniciar; editor Markdown com edição, pré-visualização, abrir e salvar (só pastas permitidas); terminal com área de saída e campo de digitação, Enter envia a linha ao PowerShell. A tela só chama a lógica já existente: nenhuma regra nova no QML.
  - Aceite: teste pytest-qt offscreen por widget: relógio simulado mostra a hora certa; Enter na calculadora com `2+3*4` mostra `14` e expressão maliciosa mostra erro; pomodoro com relógio simulado troca de etapa na tela; editor abre e salva em `tmp_path` permitido; terminal com processo simulado recebe a linha digitada e mostra a saída.
- [x] **F5-T12** — Configuração do pomodoro · P1 · [PREENCHER] · deps: F5-T11
  - Arquivos: `src/jarbas/config.py`, `src/jarbas/widgets/pomodoro.py`, `src/jarbas/ui/qml/widgets/PomodoroWidget.qml`, `tests/test_config.py`, `tests/widgets/test_pomodoro.py`.
  - Fazer: tempos de foco, pausa curta, pausa longa e focos até a pausa longa lidos e gravados no `config.toml` (padrões 25, 5, 15 e 4); edição no próprio widget, como pede a spec; valores inválidos (zero, negativos, texto) rejeitados com aviso na tela.
  - Aceite: teste grava tempos novos num `config.toml` em `tmp_path`, recarrega e o pomodoro usa os novos tempos; teste de valor inválido mantém o anterior; teste pytest-qt edita um tempo no widget e confere a gravação.
- [x] **F5-T13** — Terminal confirmado no Windows · P2 · [PREENCHER] · deps: F5-T11
  - Arquivos: `src/jarbas/widgets/terminal.py`, `tests/widgets/test_terminal.py`.
  - Fazer: rodar no Windows os testes marcados `windows` (hoje nunca rodaram); confirmar a codificação da saída do PowerShell com acentos (ex.: `Write-Output "ação"`) e, se vier errada, forçar UTF-8 na inicialização do shell (ex.: `[Console]::OutputEncoding = [Text.Encoding]::UTF8`) ou ajustar a decodificação.
  - Exige uma máquina Windows: na nuvem (Linux) a tarefa fica `BLOQUEADA` até o usuário rodar `uv run pytest -m windows` no Windows e colar o resultado. Resultado no Windows (Python 3.13): 3 passed em `tests/widgets/test_terminal.py`.
  - Aceite: `uv run pytest -m windows tests/widgets/test_terminal.py` passa no Windows, com um teste novo que confere texto acentuado na saída; resultado registrado no PR.

### F6 — Automações agendadas

- [x] **F6-T01** — Spec das automações · P0 · [PREENCHER] · deps: F1-T02
  - Arquivos: `specs/features/automations/spec.md` (via `/nova-spec`).
  - Fazer: modelo de automação (passos de script registrado ou pedido ao motor), agenda, regras de negócio fixas, segredos por variável de ambiente, execução perdida.
  - Aceite: spec com critérios AC.
- [x] **F6-T02** — Modelo e armazenamento de automações · P0 · [PREENCHER] · deps: F6-T01, F1-T07
  - Arquivos: `src/jarbas/automations/model.py`, nova migração, `tests/automations/test_model.py`.
  - Aceite: teste cria, lê, pausa e apaga automações; migração com `up`/`down` testada.
- [x] **F6-T03** — Executor de automações · P0 · [PREENCHER] · deps: F6-T02, F3-T03, F3-T06
  - Arquivos: `src/jarbas/automations/runner.py`, `tests/automations/test_runner.py`.
  - Fazer: executar passos em ordem pelo registro de ferramentas e pelo roteador de motores; registrar log de cada execução.
  - Aceite: testes com fakes cobrem sucesso, falha de passo e troca para o motor reserva no meio da execução.
- [x] **F6-T04** — Agendador interno · P0 · [PREENCHER] · deps: F6-T03
  - Arquivos: `src/jarbas/automations/scheduler.py`, `tests/automations/test_scheduler.py`.
  - Fazer: disparar automações no horário enquanto o Jarbas está aberto; ao iniciar, executar as perdidas conforme a regra da spec.
  - **Pergunta (F6-T04):** como agendar? Opções: "APScheduler dentro do app (Recomendado: biblioteca madura; roda com o Jarbas aberto, combinado com F1-T09)"; "Agendador próprio simples (menos dependências, mais código)"; "Também registrar no Agendador de Tarefas do Windows pelo próprio app (roda com o Jarbas fechado, mas mexe no sistema)".
  - Aceite: testes com relógio simulado cobrem disparo no horário e recuperação de execução perdida.
- [x] **F6-T05** — Interface de automações · P1 · [PREENCHER] · deps: F6-T04, F1-T06
  - Arquivos: `src/jarbas/ui/automations_view.py`, `tests/ui/test_automations_view.py`.
  - Fazer: listar, criar, pausar, rodar agora e ver log.
  - Aceite: teste pytest-qt cobre cada ação.
- [x] **F6-T06** — Automação de exemplo · P1 · [PREENCHER] · deps: F6-T04
  - **Pergunta (F6-T06):** qual automação de exemplo entregar? Opções: "Relatório semanal salvo em pasta local (Recomendado: respeita o local primeiro e não exige credencial)"; "Relatório semanal por e-mail no Gmail com senha de app, como no vídeo de referência (usa rede e credencial em variável de ambiente; desligada por padrão)"; "Nenhuma".
  - Arquivos: `src/jarbas/automations/examples/`, `tests/automations/test_example.py`.
  - Aceite: teste com dados sintéticos gera o relatório esperado (e-mail simulado, se escolhido).

- [x] **F6-T07** — Fechar a F6: automações no app, tela em QML e fuso local · P0 · [PREENCHER] · deps: F6-T06 (pedido do usuário: "termine a f06")
  - Arquivos: `src/jarbas/app.py`, `src/jarbas/automations/scheduler.py`, `src/jarbas/ui/automations_view.py`, `src/jarbas/ui/qml/AutomationsPopup.qml`, `src/jarbas/ui/qml/Main.qml`, `pyproject.toml`, `tests/test_app_automations.py`, `tests/ui/test_automations_screen.py`, `tests/automations/test_scheduler.py`.
  - Feito: `build_automations` liga executor, agendador e controlador ao mesmo registro e roteador do chat; o agendador liga com o app (recupera as perdidas) e desliga ao sair; botão "Automações" abre a tela (listar, criar, aprovar, pausar, rodar agora, log); agenda no fuso do Windows (antes o relógio padrão era UTC) com horário inexistente do horário de verão indo para a primeira hora válida.
  - Aceite: AC008 a AC010 e AC013 da spec pelo app montado e pela tela; `uv run pytest` passa.

### F7 — Mapeamento de ações e sugestões

- [x] **F7-T01** — Spec do mapeamento de ações · P0 · [PREENCHER] · deps: F1-T02
  - Arquivos: `specs/features/observe/spec.md` (via `/nova-spec`).
  - Fazer: observação só quando o usuário liga ("Jarbas, observe minha semana") e até desligar; indicador sempre visível; fontes (histórico do Jarbas, apps e janelas, arquivos e pastas, navegador); eventos brutos só no SQLite local; ao motor só resumo agregado, sem títulos de janela, caminhos completos ou URLs completas; botão "apagar tudo".
  - **Pergunta (F7-T01):** por quanto tempo guardar os eventos brutos? Opções: "30 dias, com botão apagar tudo (Recomendado: permite comparar semanas sem acumular indefinidamente)"; "Apagar ao gerar o resumo (máxima privacidade, sem comparação entre semanas)"; "Até o usuário apagar".
  - Aceite: spec com critérios AC e seção de privacidade.
- [x] **F7-T02** — Sessão de observação · P0 · [PREENCHER] · deps: F7-T01, F1-T07, F1-T06
  - Arquivos: `src/jarbas/observe/session.py`, nova migração (`observe_events`), `src/jarbas/ui/`, `tests/observe/test_session.py`.
  - Fazer: ligar e desligar por texto, voz e botão; indicador visível; coletores só rodam com a sessão ligada; retenção conforme a spec.
  - Aceite: testes confirmam que nenhum coletor grava com a sessão desligada e que o indicador acompanha o estado.
- [x] **F7-T03** — Coletor do histórico do Jarbas · P0 · [PREENCHER] · deps: F7-T02 · Arquivos: `src/jarbas/observe/collectors/jarbas_history.py`, `tests/observe/test_jarbas_history.py` · Aceite: comandos e ações executadas viram eventos durante a sessão.
- [x] **F7-T04** — Coletor de apps e janelas do Windows · P1 · [PREENCHER] · deps: F7-T02
  - Arquivos: `src/jarbas/observe/collectors/windows_activity.py`, `tests/observe/test_windows_activity.py`.
  - Fazer: amostrar processo e título da janela ativa (API do Windows via `ctypes`), com tempo de uso; títulos guardados só localmente.
  - Aceite: teste com fonte simulada gera eventos com processo e duração; teste real marcado `windows`.
- [x] **F7-T05** — Coletor de arquivos e pastas · P1 · [PREENCHER] · deps: F7-T02
  - Arquivos: `src/jarbas/observe/collectors/files.py`, `tests/observe/test_files_collector.py`.
  - Fazer: observar criação, movimentação e abertura em pastas escolhidas pelo usuário (`watchdog`).
  - Aceite: teste com pasta em `tmp_path` registra os eventos.
- [x] **F7-T06** — Coletor do navegador · P2 · [PREENCHER] · deps: F7-T02
  - Arquivos: `src/jarbas/observe/collectors/browser.py`, `tests/observe/test_browser_collector.py`.
  - **Pergunta (F7-T06):** como coletar a navegação? Opções: "Ler uma cópia do histórico local do navegador escolhido, só do período observado, guardando só o domínio (Recomendado: sem extensão, mínimo de dados)"; "Extensão própria no navegador (mais precisa, bem mais trabalho)". Pergunte também qual navegador (Edge, Chrome ou Firefox).
  - Aceite: teste com banco de histórico sintético extrai só domínios do período observado.
- [x] **F7-T07** — Agregador de padrões · P0 · [PREENCHER] · deps: F7-T03
  - Arquivos: `src/jarbas/observe/aggregate.py`, `tests/observe/test_aggregate.py`.
  - Fazer: encontrar sequências repetidas, horários recorrentes e frequência por app/pasta/domínio; gerar resumo agregado.
  - Aceite: teste com eventos sintéticos confere os padrões e que o resumo não contém títulos de janela, caminhos completos nem URLs completas.
- [x] **F7-T08** — Sugestões de automação sob pedido · P0 · [PREENCHER] · deps: F7-T07, F6-T05, F3-T06
  - Arquivos: `src/jarbas/observe/suggest.py`, `src/jarbas/ui/`, `tests/observe/test_suggest.py`.
  - Fazer: "Jarbas, o que dá para automatizar?" envia só o resumo ao motor ativo e mostra as sugestões; "criar automação" gera um rascunho em F6, desativado até o usuário confirmar.
  - Aceite: teste com `FakeEngine` confere que só o resumo foi enviado e que o rascunho nasce desativado.
- [x] **F7-T09** — Ligar os coletores ao app · P0 · [PREENCHER] · deps: F7-T04, F7-T05, F7-T06, F7-T08
  - Contexto: os coletores de apps, arquivos e navegador existem e são testados com fontes simuladas, mas só o histórico do Jarbas está ligado em `app.py`. `start()` sem argumentos liga só `historico`, então `record()` recusaria as outras fontes mesmo com os coletores ligados.
  - Arquivos: `src/jarbas/app.py`, `src/jarbas/ui/observe_view.py`, QML da tela de observação, novo `src/jarbas/observe/runner.py`, `src/jarbas/observe/collectors/browser.py`, `src/jarbas/observe/collectors/files.py`, `tests/observe/test_runner.py`, `tests/observe/test_browser_collector.py`, `tests/observe/test_files_collector.py`.
  - Fazer: (1) tela de observação com caixa de marcar por fonte e seletor de pastas restrito às pastas permitidas; `start()` recebe as fontes e pastas escolhidas; a voz continua só ligando e desligando (com `historico`). (2) Laço no asyncio que roda só com a sessão ligada: amostra a janela ativa a cada 2 s, `drain()` dos arquivos a cada 5 s, navegador a cada 5 min e ao desligar; ao desligar, `finish()` e `stop_watching()`. (3) Cópia e leitura do histórico do Chrome em `asyncio.to_thread`; a gravação volta à thread da interface (a conexão SQLite é dela). (4) Navegador incremental: guarda o último `visit_time` lido e não grava visita repetida. (5) Pasta que sumiu ou deixou de ser permitida: o coletor dela para e a tela avisa, sem parar as outras fontes (spec, casos de borda).
  - Aceite: teste pytest-qt com fontes simuladas confere que ligar com fontes escolhidas gera eventos de cada fonte e que desligar para a coleta na hora; teste confere que duas leituras seguidas do navegador não duplicam visitas; teste confere que a leitura do histórico não roda na thread da interface; teste de pasta removida. Nenhum teste lê janelas, pastas ou navegador reais.
- [ ] **F7-T10** — Checagem manual no Windows · P1 · [PREENCHER] · deps: F7-T09 · BLOQUEADA: requer máquina Windows (checagem manual)
  - Arquivos: `docs/checklists/observe-windows.md` (roteiro e resultado), ajustes em `specs/features/observe/spec.md` se algo não funcionar.
  - Fazer: no Windows, com o app rodando: (1) janela ativa real vira evento com processo e duração; (2) histórico do Chrome lido **com o navegador aberto** (cópia sem erro de arquivo travado; visitas recentes aparecem); (3) criação, movimentação e **abertura** de arquivo numa pasta escolhida; (4) a interface não trava durante a leitura do histórico. Rodar também os testes marcados `windows`.
  - Decisão já tomada: se a abertura de arquivo não gerar evento no Windows (o watchdog só a emite no Linux, ao que parece), tirar "aberto" da spec e ficar com criado e movido.
  - Aceite: roteiro preenchido com resultado de cada item (passou, falhou, com evidência) no PR.

### F8 — Controle do PC e apps de escritório

Spec: `specs/features/desktop-control/spec.md`. Bibliotecas do Windows (`pywin32`, `pywinauto`, teclado/mouse) importadas sob demanda, para os testes rodarem no Linux com backends simulados. Nenhum teste opera janela, Outlook, Teams ou WhatsApp reais.

- [x] **F8-T01** — Spec do controle do PC e apps de escritório · P0 · [PREENCHER] · deps: F3-T01, F4-T05
  - Arquivos: `specs/features/desktop-control/spec.md`, `specs/constitution.md` (exceção à regra 5).
  - Aceite: spec com AC001 a AC020, seção de segurança e decisões registradas na tabela.
- [x] **F8-T02** — Confirmação no registro de ferramentas · P0 · [PREENCHER] · deps: F8-T01
  - Arquivos: `src/jarbas/tools/registry.py`, `src/jarbas/ui/chat.py`, `src/jarbas/app.py`, `src/jarbas/config.py`, `tests/tools/test_registry_confirm.py`.
  - Fazer: marcar ferramenta como "confirma" no registro; a chamada espera `confirm` (o mesmo diálogo que hoje serve as nativas do Claude) com tempo limite `confirm_timeout_seconds` (padrão 30); vale para Claude, Gemini, Gemma e o motor falso. Config `desktop_control_enabled` (padrão `false`): desligada, nenhuma ferramenta da F8 é registrada.
  - Aceite: AC001.
- [x] **F8-T03** — Abrir pastas, documentos e sites; controlar o navegador · P0 · [PREENCHER] · deps: F8-T02, F3-T02
  - Arquivos: `src/jarbas/tools/desktop_open.py`, `src/jarbas/tools/browser.py`, `src/jarbas/config.py` (`site_aliases`), `tests/tools/test_desktop_open.py`, `tests/tools/test_browser.py`.
  - Fazer: `open_path` e `find_documents` com `scoped_path` e lista de extensões permitidas (executáveis e scripts recusados); `open_website` com apelidos, só `http`/`https`; `media_play_pause` pela tecla de mídia; `close_browser` com fechamento normal das janelas do navegador padrão, nunca matando o processo. Abridor, teclas e janelas atrás de backends simulados nos testes.
  - Aceite: AC002, AC003, AC015.
- [x] **F8-T04** — Teclado e mouse com parada de emergência · P0 · [PREENCHER] · deps: F8-T02
  - Arquivos: `src/jarbas/tools/input.py`, `pyproject.toml`, `tests/tools/test_input.py`.
  - **Pergunta (F8-T04):** biblioteca de teclado e mouse? Opções: "pyautogui (Recomendado: parada no canto pronta, licença BSD, simples)"; "pynput (só entrada, sem parada pronta)"; "só pywinauto (sem coordenadas)".
  - Fazer: `type_text` (até 2000 caracteres), `press_keys` (lista permitida; bloqueia combinações com `win`, `ctrl+alt+del`, `ctrl+shift+esc` e parecidas), `mouse_click` (recusa fora da tela), `mouse_scroll`; parada de emergência cancela a sequência do pedido.
  - Aceite: AC004, AC005 (exceto `click_element`), AC006.
- [x] **F8-T05** — Base de automação de janelas e Office online · P0 · [PREENCHER] · deps: F8-T04
  - Arquivos: `src/jarbas/tools/windows_ui.py`, `src/jarbas/tools/office_online.py`, `pyproject.toml` (`pywinauto`), `tests/tools/fakes_ui.py`, `tests/tools/test_windows_ui.py`, `tests/tools/test_office_online.py`.
  - Fazer: camada fina sobre UI Automation (achar janela pelo título, focar, achar elemento por nome/papel, ler texto, digitar numa busca e listar resultados), com árvore simulada para os testes; `click_element`; `office_online_find`.
  - Aceite: AC005 (`click_element`), AC011.
- [x] **F8-T06** — Outlook: contatos e envio de e-mail · P0 · [PREENCHER] · deps: F8-T02, F3-T02
  - Arquivos: `src/jarbas/tools/outlook.py`, `pyproject.toml` (`pywin32`), `tests/tools/test_contacts.py`, `tests/tools/test_outlook.py`.
  - Fazer: busca de contato por nome e apelido sem acento nem maiúscula, com escolha na tela quando houver vários; `send_email` com anexo de pasta permitida; mensagem clara sem Outlook clássico.
  - Aceite: AC007 (parte do Outlook), AC008.
- [x] **F8-T07** — Teams: ligar e encerrar · P1 · [PREENCHER] · deps: F8-T05
  - Arquivos: `src/jarbas/tools/teams.py`, `tests/tools/test_teams.py`, `tests/tools/test_contacts.py`.
  - Fazer: procurar a pessoa na busca do Teams, escolha na tela quando houver várias, abrir o chat e iniciar ligação de áudio ou vídeo; `teams_hang_up` pelo atalho de encerrar.
  - Aceite: AC007 (parte do Teams), AC009.
- [x] **F8-T08** — WhatsApp Desktop: mensagem e chamada · P1 · [PREENCHER] · deps: F8-T05
  - Arquivos: `src/jarbas/tools/whatsapp.py`, `tests/tools/test_whatsapp.py`, `tests/tools/test_contacts.py`.
  - Fazer: procurar o contato na busca do WhatsApp, abrir a conversa, parar se houver rascunho, digitar e só apertar Enter após a confirmação; `whatsapp_answer` atende ou recusa.
  - Aceite: AC007 (parte do WhatsApp), AC010.
- [x] **F8-T09** — Resumos de e-mail e Teams · P1 · [PREENCHER] · deps: F8-T06, F8-T07, F3-T06
  - Arquivos: `src/jarbas/tools/summaries.py`, `src/jarbas/tools/teams.py`, `src/jarbas/tools/outlook.py`, `tests/tools/test_summaries.py`, `tests/tools/test_teams_read.py`.
  - Fazer: ler desde o último resumo de cada fonte (`summary_last_email_at`, `summary_last_teams_at` na tabela `settings`; primeiro resumo: 24 h; teto 50); Teams abre cada chat não lido e volta à tela anterior; conteúdo marcado como dado externo, sem endereço nem anexo; recusa com o Gemini; a marca só avança depois do resumo entregue; rodada de resumo sem ferramentas de envio, ligação, digitação ou clique.
  - Aceite: AC016, AC017, AC018.
- [x] **F8-T10** — Ligar no app, voz e privacidade · P0 · [PREENCHER] · deps: F8-T03, F8-T06, F8-T07, F8-T08, F8-T09, F4-T05
  - Arquivos: `src/jarbas/app.py`, `src/jarbas/voice/commands.py`, `tests/test_app_wiring.py`, `tests/voice/test_commands.py`, `tests/tools/test_desktop_privacy.py`.
  - Fazer: registrar as ferramentas da F8 quando `desktop_control_enabled`; comandos de voz sem motor ("abra o <apelido>", "play", "pausa", "feche o navegador", "encerra a ligação", "atende/recusa o WhatsApp"); conferir que nada devolvido ao motor tem e-mail, telefone ou caminho absoluto, e que o log não guarda corpo de mensagem nem contato.
  - Aceite: AC012, AC013, AC014, AC019.
- [ ] **F8-T11** — Checagem manual no Windows · P1 · [PREENCHER] · deps: F8-T10 · BLOQUEADA: requer máquina Windows (checagem manual)
  - Arquivos: `docs/checklists/desktop-control-windows.md`, ajustes na spec se algo não funcionar.
  - Fazer: com Outlook clássico, Teams novo, WhatsApp Desktop, Chrome e um Word online reais: conferir cada ferramenta, os atalhos e elementos de janela listados nas questões em aberto da spec, o aviso de segurança do Outlook e a parada de emergência. Rodar os testes marcados `windows`.
  - Aceite: AC020; roteiro preenchido com resultado de cada item no PR.

### F9 — Modo offline acelerado

Spec: `specs/features/offline-mode/spec.md` e `specs/features/foundry-local/spec.md`. Pedido do usuário: online com o Claude (interruptor de F3-T09), offline com IA local, rápido no notebook de referência. Desde F9-T13 a IA local roda pelo **Foundry Local**. O Ollama e o Hugging Face são bloqueados na rede do notebook.

**Configuração atual (vale para todas as tarefas abaixo; não pergunte de novo):**
- Motor local: `src/jarbas/engines/local.py`, classe `LocalEngine`. O nome interno do motor continua `"gemma"` no roteador, na configuração (`engine = "gemma"`) e no QML; na tela ele aparece como "IA local". **Não renomeie** esse identificador.
- Servidor: Foundry Local em `localhost`, API compatível com a OpenAI (`POST <url>/v1/chat/completions`), chamada com `httpx`. O endereço vem de `local_url` ou da saída de `foundry status`; o nome completo da variante vem de `foundry model load <apelido>`.
- Modelo padrão: `qwen3-4b` (`local_model`). Com Qwen3, `/no_think` vai no fim da última mensagem do usuário e de cada resultado de ferramenta.
- Já existe em `local.py` e **não deve ser refeito**: temperatura 0,2 (`TEMPERATURE`), `MAX_TOKENS = 400`, `MAX_TOOL_ROUNDS = 10`, guarda contra chamada repetida (`REPEATED_CALL`), rodada sem ferramentas depois de uma rodada com todas as ferramentas certas (`ANSWER_NOW`), aviso de resposta vazia (`EMPTY_ANSWER`), filtro por assunto (`select_tools`, F9-T06), aquecimento (`warm_up`, chamado por `warm_up_local` em `app.py` só no modo "IA local").
- Opções exclusivas do Ollama (`keep_alive`, `num_ctx`) **não se aplicam** e não devem ser criadas.
- Medido no notebook (i5-1145G7, Iris Xe, 16 GB, 0,4 a 1,3 GB livres): cerca de 8 tokens/s gerando e 170 tokens/s lendo o prompt. Depois de F9-T15: pedido "procure reuniao nos .md" em 2 rodadas e 20,7 s (1.453 tokens de prompt na primeira rodada).
- Testes da IA local usam o cliente `httpx` simulado de `tests/engines/test_local.py` (funções `_client`, `_answer`, `_engine`, `_registry`, `_collect`). Testes **nunca** chamam o Foundry real nem rodam o `foundry`.
- Arquivos citados como `engines/gemma.py` ou `tests/engines/test_gemma.py` em tarefas antigas agora são `engines/local.py` e `tests/engines/test_local.py`.

- [x] **F9-T01** — Spec do modo online/offline e da IA local acelerada · P0 · [PREENCHER] · deps: F3-T09
  - Arquivos: `specs/features/offline-mode/spec.md`.
  - Aceite: spec com AC001 a AC011 e decisões registradas na tabela.
- [x] **F9-T02** — Script de medição dos modelos locais · P0 · M · deps: F9-T06
  - Arquivos: `src/jarbas/engines/local.py` (método `probe`), `scripts/bench_local.py`, `scripts/bench_prompts.toml`, `tests/engines/test_local.py`, `tests/scripts/test_bench_local.py`.
  - Contexto: a regra de estilo proíbe falar com o servidor da IA local fora de `src/jarbas/engines/`. Por isso o script usa um método novo do `LocalEngine` e não monta pedidos HTTP sozinho.
  - Fazer:
    1. Em `LocalEngine`, criar `async def probe(self, request: str) -> ProbeResult`. Hoje `_round` devolve só a mensagem; separe a chamada HTTP num `_post(history, tool_defs) -> dict[str, Any]` que devolve o JSON inteiro (com `usage`) e faça `_round` usar `_post`, sem mudar o comportamento. `probe` faz **uma** chamada a `_post` com o system prompt, o pedido do usuário (com `/no_think` nos Qwen3) e as ferramentas de `_tool_defs(request)`. Ele **não executa** nenhuma ferramenta. `ProbeResult` é um `@dataclass(frozen=True)` com `tool: str` (vazio se o modelo respondeu em texto), `args: dict[str, Any]`, `seconds: float`, `prompt_tokens: int` e `completion_tokens: int` (de `usage`; 0 se faltar).
    2. `scripts/bench_prompts.toml`: 30 itens `[[prompt]]` em pt-BR, cada um com `text`, `tool` (nome esperado, ou `""` para conversa) e `args` (só os argumentos principais, ex.: `{ pattern = "reuniao" }`). Distribua entre os assuntos de `src/jarbas/tools/topics.py`: 10 de arquivos (`search_text`, `find_files`, `read_file`, `list_dir`), 6 de sistema (`get_time`, `open_app`), 6 de web (`open_website`), 4 de tela (`type_text`, `press_keys`) e 4 de conversa sem ferramenta.
    3. `scripts/bench_local.py` com `argparse`: `--models qwen3-4b,phi-4-mini` (obrigatório), `--prompts` (padrão `scripts/bench_prompts.toml`), `--csv <arquivo>` (opcional), `--url` (opcional, repassado como `local_url`). Para cada modelo, cria um `LocalEngine` com o registro montado como em `tests/tools/test_tool_topics.py` (`build_registry` com uma pasta temporária vazia em `allowed_folders` e `shell_enabled=True`, mais `build_desktop_tools`), e chama `probe` para cada pedido. Pedido cuja ferramenta esperada não está no registro (ex.: widgets, que exigem o painel) é pulado e listado no fim. Acerto da ferramenta: nome igual. Acerto dos argumentos: cada argumento esperado aparece no recebido, sem diferenciar maiúsculas e acentos. Imprime uma tabela por modelo (acerto de ferramenta, acerto de argumentos, tempo médio, tempo máximo, tokens de prompt médios) e grava o CSV com uma linha por pedido, se pedido.
    4. O script é rodado à mão no Windows e nunca pelo pytest. Ele recusa `--url` que não seja `localhost` ou `127.0.0.1`, com `validate_local_url` de `config.py`.
  - Testes: em `tests/engines/test_local.py`, `probe` devolve ferramenta, argumentos e tokens com o cliente simulado e não chama o registro (use uma ferramenta que levanta erro se for chamada). Em `tests/scripts/test_bench_local.py`, importe as funções do script (deixe a lógica em funções puras: `load_prompts`, `score`, `format_table`) e confira a pontuação e a tabela com resultados falsos, sem servidor.
  - Aceite: AC009 da spec `offline-mode`; `uv run python scripts/bench_local.py --help` funciona.
- [x] **F9-T03** — Comandos fixos também no texto digitado · P0 · M · deps: F9-T01
  - Arquivos: `src/jarbas/ui/chat.py`, `tests/ui/test_text_commands.py`.
  - Contexto: a tabela de comandos de voz é `VoiceRouter` (`src/jarbas/voice/commands.py`). O `ChatController` já recebe um em `self._voice.router` (`VoiceServices`, montado sempre em `app.py`). Hoje só a voz passa por ele (`_handle_voice`, linha com `voice.router.route(text)`).
  - Fazer:
    1. Renomear o corpo atual de `ChatController.submit` (a partir de `history = [...]`) para `async def _ask_engine(self, text: str) -> None`. A parte do `observe` continua em `submit`, antes da tabela.
    2. Em `submit`, depois do `observe` e antes do motor: se `self._voice` existir, `routed = await self._voice.router.route(text)`. Se for `ToEngine`, chamar `await self._ask_engine(routed.text)`. Se for `Reply`, mostrar sem falar: acrescentar o usuário e a resposta no chat e salvar (como `_deliver_reply`, sem `_speak`), e chamar `self._refresh_voice_prompt()` para mostrar os botões Sim e Não quando a regra pedir confirmação. Sem `self._voice`, vai direto a `_ask_engine`.
    3. No fluxo de voz, trocar `await self.submit(routed.text)` por `await self._ask_engine(routed.text)`, para o texto não passar duas vezes pela tabela.
    4. `run_powershell` continua só digitado e com confirmação; a tabela de voz não tem regra para ele e não deve ganhar.
  - Testes (`tests/ui/test_text_commands.py`, pytest-qt, `FakeEngine`): "que horas são?" digitado responde sem chamar o motor (o `FakeEngine` não recebe mensagem); "me conte uma piada" vai ao motor; uma regra com `confirm=True` (ex.: "grava oi no arquivo notas.md", com `write_file` no registro de teste e `tmp_path` como pasta permitida) mostra `voicePrompt` e só roda depois de `confirmVoice()`; o fluxo de voz não chama a tabela duas vezes.
  - Aceite: AC002 da spec `offline-mode`.
- [x] **F9-T04** — Histórico curto, prefixo estável e nome do modelo na tela · P0 · M · deps: F9-T01
  - Arquivos: `specs/features/offline-mode/spec.md` (AC003 a AC006 já revistos para o Foundry), `src/jarbas/engines/local.py`, `src/jarbas/config.py`, `src/jarbas/ui/chat.py`, `src/jarbas/ui/qml/Theme.qml`, `tests/engines/test_local.py`, `tests/test_config.py`, `tests/ui/test_engine_indicator.py`.
  - Contexto: temperatura, limite de tokens e aquecimento já existem (ver "Configuração atual"). Falta o histórico curto, a prova do prefixo estável e o nome do modelo no indicador.
  - Fazer:
    1. `config.py`: campo `local_history_messages: int = 12` (constante `DEFAULT_LOCAL_HISTORY_MESSAGES`), lido e gravado no `config.toml`; valor menor que 2 é recusado com `ValueError` em pt-BR, como os outros campos.
    2. `LocalEngine.__init__` recebe `history_messages: int = DEFAULT_LOCAL_HISTORY_MESSAGES`; em `reply`, só as últimas `history_messages` mensagens vão depois do system prompt. Em `app.py`, `build_engine` repassa `config.local_history_messages`.
    3. Indicador: quando o motor ativo é a IA local, o rótulo mostra "IA local · <local_model>" (ex.: "IA local · qwen3-4b"). Faça no Python (`ChatController`, que já expõe o nome do motor) e só exiba no QML. Nas mensagens de aviso de `chat.py` que dizem "IA local", inclua o modelo da mesma forma.
  - Testes: com 20 mensagens e `history_messages=12`, o pedido leva o sistema e só as 12 últimas; dois pedidos seguidos com o mesmo assunto mandam o mesmo system prompt e a mesma lista de ferramentas, na mesma ordem (AC006); configuração lê, grava e recusa `local_history_messages`; o indicador mostra "IA local · qwen3-4b".
  - Aceite: AC003, AC004 e AC006 da spec `offline-mode` (AC005 já cumprido em F9-T13).
- [x] **F9-T05** — Avisos e dicas do modo automático · P1 · P · deps: F9-T04, F3-T09
  - Arquivos: `src/jarbas/ui/chat.py` (avisos de troca), `src/jarbas/ui/qml/Theme.qml` (dica do modo automático), `tests/ui/test_engine_indicator.py`.
  - Contexto: a ordem Claude → Gemini → IA local (e Gemini → IA local com o Claude desligado) já existe desde F3-T06 e F3-T09 e cobre AC001. Hoje a dica do automático em `Theme.qml` é fixa: "Claude primeiro; Gemini e IA local se ele falhar".
  - Fazer: a dica do automático acompanha o interruptor do Claude. Com o Claude desligado: "Gemini primeiro; IA local se ele falhar". O texto vem do Python (propriedade do controlador ou da ponte de configurações) e o QML só exibe. Os avisos de troca dizem "IA local · <modelo>" (de F9-T04).
  - Testes: pytest-qt confere a dica e o aviso com o Claude ligado e desligado.
  - Aceite: AC001 continua passando; os testes novos passam.
- [x] **F9-T06** — Ferramentas por assunto · P1 · P · deps: F9-T15
  - Arquivos: `src/jarbas/tools/topics.py`, `src/jarbas/engines/local.py`, `tests/tools/test_tool_topics.py`, `tests/engines/test_local.py`.
  - Fazer: mapa fixo assunto → ferramentas e palavras-chave sem acento; a IA local manda só as ferramentas dos assuntos do pedido; sem assunto, todas; ferramenta sem assunto vai sempre.
  - Aceite: AC007 da spec `offline-mode`; medição no notebook registrada no PR.
- [x] **F9-T07** — Limite de tentativas depois de erro de ferramenta · P1 · P · deps: F9-T06
  - Arquivos: `src/jarbas/engines/local.py`, `tests/engines/test_local.py`.
  - Contexto: hoje um resultado que começa com `ERROR_PREFIX` ("erro:") volta ao modelo, e ele pode tentar de novo até `MAX_TOOL_ROUNDS` (10). Cada rodada custa de 7 a 14 s no notebook.
  - Fazer: contar as rodadas com pelo menos um erro. Na **segunda** rodada com erro, a rodada seguinte vai sem ferramentas e com `ANSWER_NOW` (igual ao que F9-T15 faz depois de sucesso), para o modelo explicar o erro ao usuário. Uma rodada com erro seguida de uma certa continua como hoje.
  - Testes: erro, depois acerto → responde com o resultado; erro, depois erro → a terceira rodada vai sem `tools` e a resposta final é texto; o registro é chamado só duas vezes.
  - Aceite: AC008 da spec `offline-mode`.
- [ ] **F9-T08** — Medição no Windows e escolha do modelo · P0 · P · deps: F9-T02, F9-T04, F9-T07 · BLOQUEADA: requer o notebook Windows com o Foundry Local
  - Arquivos: `docs/checklists/offline-windows.md`, `docs/PLANO-DESENVOLVIMENTO.md` (decisão), `src/jarbas/config.py` (só se o modelo padrão mudar).
  - Fazer (o usuário roda no notebook; o executor só prepara o roteiro e registra):
    1. Criar `docs/checklists/offline-windows.md` com os passos: `foundry model list` (copiar os apelidos com suporte a ferramentas); para cada candidato, `foundry model download <apelido>`; fechar o que puder para liberar memória; `uv run python scripts/bench_local.py --models qwen3-4b,<outros> --csv bench.csv`; colar a tabela no roteiro. Candidatos sugeridos (confirmar os nomes na lista): `qwen3-4b`, `qwen3-1.7b`, `phi-4-mini`.
    2. Com a tabela colada, perguntar.
  - **Pergunta (F9-T08):** qual modelo principal e se vale um modelo rápido? Opções montadas com os números da tabela (acerto e tempo médio de cada modelo), com a recomendada primeiro: o modelo com maior acerto de ferramenta cujo tempo médio fique abaixo de 15 s.
  - Aceite: AC011; tabela e decisão registradas.
- [ ] **F9-T09** — Cascata de modelo rápido e principal · P2 · M · deps: F9-T08 · só se a decisão de F9-T08 escolher um modelo rápido
  - Arquivos: `src/jarbas/engines/local.py`, `src/jarbas/config.py`, `tests/engines/test_local.py`, `tests/test_config.py`.
  - Fazer: `local_fast_model` (padrão vazio = desligado). Com ele definido, pedidos de até 12 palavras com assunto reconhecido (`topics_for` não vazio) vão primeiro ao modelo rápido. Se a primeira rodada dele não trouxer uma chamada de ferramenta com nome existente no registro, o pedido inteiro sobe para `local_model` uma vez. Cada modelo tem sua variante descoberta por `foundry model load`.
  - Atenção à memória: o notebook tem pouca RAM livre. Carregar dois modelos pode falhar; nesse caso o motor usa só o principal e mostra o aviso "Memória insuficiente para o modelo rápido".
  - Aceite: AC010 da spec `offline-mode`.
- [ ] **F9-T10** — Outro motor de execução local · P2 · P · deps: F9-T08 · só se a medição mostrar lentidão
  - Contexto: a tarefa original comparava o llama.cpp com Vulkan ao Ollama. O Foundry Local já roda na Iris Xe (variante `-gpu` carregada no notebook), então a comparação perdeu o motivo.
  - **Pergunta (F9-T10):** a tarefa ainda faz sentido? Opções: "Cancelar (Recomendado: o Foundry já usa a GPU integrada e a medição de F9-T08 decide o modelo)"; "Comparar o llama.cpp com Vulkan ao Foundry, com os mesmos pedidos de F9-T02 (exige baixar binários do GitHub e um modelo GGUF fora do Hugging Face)".
  - Aceite: decisão na tabela; se cancelada, marcar `- [x]` com "cancelada" no título.
- [x] **F9-T11** — Incluir o Gemini nas decisões (automático e resumos) · P0 · [PREENCHER] · deps: F9-T01 (pedido do usuário)
  - Arquivos: `src/jarbas/tools/summaries.py`, `tests/tools/test_summaries.py`, `tests/tools/test_teams_read.py`, `specs/constitution.md`, `specs/features/desktop-control/spec.md`, `specs/features/offline-mode/spec.md`.
  - Fazer: o Gemini fica na ordem automática; os resumos de e-mail e Teams valem para os três motores (sem motor identificado, nada é lido); exceção à regra 5 da constituição retirada.
  - Aceite: AC001 da spec `offline-mode` e AC017 revisto da spec `desktop-control`.
- [x] **F9-T12** — Ferramentas equivalentes às nativas do Claude Code, com terminal · P0 · M · deps: F9-T11 (pedido do usuário)
  - Arquivos: `specs/features/native-tools/spec.md`, `src/jarbas/tools/dev.py`, `src/jarbas/tools/registry.py`, `src/jarbas/config.py`, `src/jarbas/app.py`, `src/jarbas/ui/chat.py`, `tests/tools/test_dev_tools.py`, `tests/test_app_wiring.py`, `tests/test_config.py`, `.claude/rules/security.md`, `specs/constitution.md`, `CLAUDE.md`.
  - Fazer: `find_files` (Glob), `search_text` (Grep), `edit_file` (Edit, com confirmação) e `run_powershell` (Bash, com confirmação, bloqueado em pedidos por voz, só com `shell_enabled`) no registro único, para os três motores.
  - Aceite: AC da spec `native-tools`.
- [x] **F9-T13** — Motor local pelo Foundry Local no lugar do Ollama · P0 · M · deps: F9-T12 (pedido do usuário)
  - Arquivos: `specs/features/foundry-local/spec.md`, `src/jarbas/engines/local.py` (substitui `engines/gemma.py`), `src/jarbas/config.py` (`local_model`, `local_url`), `src/jarbas/app.py`, `src/jarbas/ui/chat.py`, `src/jarbas/ui/settings.py`, `src/jarbas/ui/qml/Theme.qml`, `src/jarbas/ui/qml/SettingsDialog.qml`, `pyproject.toml` (sai `ollama`), `tests/engines/test_local.py`, `tests/test_config.py`, `tests/test_app_wiring.py`.
  - Contexto: medido pelo usuário no notebook de referência: `qwen3-4b` na Iris Xe, cerca de 8 tokens/s gerando, chamada de ferramenta correta em 9,1 s com 3 ferramentas e `/no_think`.
  - Aceite: AC001 a AC008 da spec `foundry-local`.
- [x] **F9-T14** — Descrição dos parâmetros das ferramentas · P0 · P · deps: F9-T13 (escolha do usuário)
  - Arquivos: `specs/features/tool-params/spec.md`, `src/jarbas/tools/registry.py` (`params`), todas as `src/jarbas/tools/*.py` com parâmetros, `tests/tools/test_registry.py`.
  - Aceite: AC001 e AC002 da spec `tool-params` por teste; AC003 por checagem manual no notebook.
- [x] **F9-T15** — IA local responde logo depois da ferramenta e com limite de 400 tokens · P0 · P · deps: F9-T14 (medição do usuário)
  - Arquivos: `src/jarbas/engines/local.py`, `tests/engines/test_local.py`, `specs/features/foundry-local/spec.md`.
  - Contexto: com F9-T14 a primeira chamada veio certa (AC003 de `tool-params` cumprido), mas o modelo inventou outra ação e depois pensou 135 s.
  - Aceite: AC012 e AC013 da spec `foundry-local`.

- [ ] **F9-T16** — Fala→texto que funcione na rede do notebook · P1 · M · deps: F9-T03 (pedido do usuário) · BLOQUEADA: dúvida — confirmar no notebook se `foundry model list` mostra um modelo whisper e qual API de transcrição o Foundry expõe (não verificado)
  - Contexto: a transcrição atual (`src/jarbas/voice/stt.py`, `WhisperTranscriber`) usa o `faster-whisper`, que baixa o modelo do Hugging Face, bloqueado na rede do notebook. Sem o modelo, a voz mostra `ModelMissingError`. A fala (texto→fala) já tem a voz do Windows (pyttsx3) como alternativa e não faz parte desta tarefa. A rede libera `alphacephei.com` (Vosk) e o catálogo de modelos do Foundry Local.
  - **Pergunta (F9-T16):** de onde vem a transcrição no notebook? Opções: "Vosk com o modelo pequeno em pt-BR de `alphacephei.com` (Recomendado: a rede libera o site, o modelo tem dezenas de MB e roda na CPU sem disputar a GPU com a IA local)"; "Whisper pelo Foundry Local (só se `foundry model list` mostrar um modelo whisper no notebook; o usuário confere antes)"; "Manter o faster-whisper e copiar o modelo de outra máquina para a pasta de modelos (sem código novo; depende de outra rede)".
  - Fazer (se a resposta for Vosk; com outra resposta, reescreva os passos e registre na tabela antes de implementar):
    1. Spec curta em `specs/features/vosk-stt/spec.md` (`/nova-spec`), com os critérios abaixo.
    2. Dependência `vosk` no `pyproject.toml` (`uv add vosk`).
    3. `src/jarbas/voice/stt_vosk.py`: `VoskTranscriber` com o mesmo método público de `WhisperTranscriber` (`async def transcribe(self, audio: bytes) -> str`), rodando o reconhecedor em `asyncio.to_thread`. Modelo procurado em `<models_dir>/vosk-pt`; ausente levanta `ModelMissingError` com a instrução de baixar o modelo pequeno em pt-BR de `alphacephei.com/vosk/models` e descompactar nessa pasta. Nada é baixado sozinho.
    4. `config.py`: `stt_engine` com `"whisper"` (padrão atual) ou `"vosk"`; outro valor é recusado. `app.py` escolhe o transcritor por esse campo.
    5. Tela de Configurações: seletor "Reconhecimento de voz" com Whisper e Vosk, gravando `stt_engine`.
  - Testes: `VoskTranscriber` com um reconhecedor falso injetado (nunca o modelo real); modelo ausente levanta `ModelMissingError`; configuração lê, grava e recusa `stt_engine`; `app.py` monta o transcritor certo.
  - Aceite: critérios da spec nova; checagem manual no notebook anotada no PR (falar "que horas são" e ver a resposta).

### Fase final: validação e limpeza (`executor: sonnet`)

Executada por `/validar-e-limpar`. Todas as tarefas dependem de **todas** as tarefas de F1 a F9. FV-T07 é a última tarefa do plano.

- [ ] **FV-T01** — Validação inicial (linha de base) · P0 · deps: F1–F9 · Aceite: resultado de `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` e build PyInstaller registrado no PR.
- [ ] **FV-T02** — Código morto · P0 · deps: FV-T01 · Aceite: inventário no PR; verificação igual ou melhor que a linha de base.
- [ ] **FV-T03** — Documentos obsoletos · P1 · deps: FV-T01 · Aceite: specs e docs coerentes com o código; inventário no PR.
- [ ] **FV-T04** — Dados de banco sem uso · P1 · deps: FV-T01 · Aceite: migração reversível no PR com teste de `up`/`down`; nada aplicado no banco real.
- [ ] **FV-T05** — Organização · P2 · deps: FV-T01 · Aceite: pastas e nomes no padrão; verificação igual ou melhor que a linha de base.
- [ ] **FV-T06** — Validação final · P0 · deps: FV-T02, FV-T03, FV-T04, FV-T05 · Aceite: tudo que passava na linha de base continua passando.
- [ ] **FV-T07** — Negar ao Claude o acesso aos caminhos sensíveis · P0 · deps: FV-T06
  - Contexto: durante o desenvolvimento (F1 a FV-T06) o acesso fica **aberto** por decisão do usuário. Esta é a última tarefa do plano.
  - Arquivos: `.claude/settings.json` (`permissions.deny`), `CLAUDE.md` (linha "Caminhos sensíveis"), `.claude/rules/security.md`.
  - Fazer: acrescentar regras `Read(...)` em `permissions.deny` para os caminhos escolhidos (regra `Read` também bloqueia `Edit` e `Write` no mesmo caminho) e trocar o `[PREENCHER]` do `CLAUDE.md` pela lista final.
  - **Pergunta (FV-T07):** quais caminhos o Claude fica proibido de ler e editar? (seleção múltipla) Opções: "`.env*` e chaves — `./.env`, `./.env.*`, `**/*.pem`, `**/*.key` (Recomendado: o repositório é público e segredos nunca devem entrar no contexto)"; "Dados locais do Jarbas — `~/AppData/Local/Jarbas/**` e `~/AppData/Roaming/Jarbas/**` (Recomendado: banco e mapeamento de ações são dados pessoais reais; confirme o caminho real definido em F1-T03)"; "Modelos e artefatos — `./models/**`, `./build/**`, `./dist/**`, `./.venv/**` (grandes e inúteis para leitura)".
  - Aceite: `python -m json.tool .claude/settings.json` passa; teste novo `tests/test_claude_settings.py` confere que cada caminho escolhido está em `permissions.deny`; validação igual à de FV-T06.

## 6. Sugestões fora do escopo

Ideias que não entram no backlog sem decisão do usuário:
- Cache de respostas repetidas para economizar tokens.
- Integrações de mensagens (WhatsApp, Telegram) e controle pelo celular.
- Botão "Entrar no Claude" procura o `claude` só no PATH (`ui/claude_login.py`), mas o motor usa o `claude.exe` que vem no pacote `claude-agent-sdk`; sem Claude Code instalado, o botão diz "não encontrado" (achado na checagem manual no Windows, 2026-12-11).
- Quando o Claude falha, `ClaudeEngine.reply` levanta a exceção dentro do `async for` do SDK e o terminal mostra `async generator ignored GeneratorExit`; fechar o gerador do SDK antes de levantar (mesma checagem).

## 7. Decisões tomadas

| Data | ID da tarefa | Pergunta | Escolha |
|---|---|---|---|
| 2026-12-10 | setup | Stack | Python + uv; interface PySide6/Qt; motor principal Claude Agent SDK |
| 2026-12-10 | setup | Motor reserva | Gemini pela API gratuita do Google AI Studio (`google-genai`), com os mesmos poderes do Claude; troca quando o Claude esgota ou por configuração |
| 2026-12-10 | setup | Interface | Rosto feito de rede neural (nós e conexões que pulsam e mexem a boca ao falar) |
| 2026-12-10 | setup | Sistema | Só Windows; macOS e Linux fora do escopo |
| 2026-12-10 | setup | Ferramentas | uv, pytest (sem meta de cobertura, teste por tarefa), Ruff, mypy, PyInstaller |
| 2026-12-10 | setup | Git | Conventional Commits; branches `feat/<ID>-slug` |
| 2026-12-10 | setup | Mapeamento de ações | Fontes: histórico do Jarbas, apps e janelas, arquivos e pastas, navegador; coleta só quando o usuário liga; eventos só locais, ao motor só resumo |
| 2026-12-10 | setup | Banco na limpeza | Só migração reversível no PR |
| 2026-12-10 | setup | Caminhos sensíveis | Acesso aberto durante o desenvolvimento; bloqueio só na última tarefa (FV-T07) |
| 2026-12-10 | F1-T02 | Persona do Jarbas | Mordomo formal em pt-BR, com humor e piadas discretas (resposta livre do usuário; respostas curtas de 1 a 3 frases por padrão, em `specs/context.md`) |
| 2026-12-10 | F1-T05 | Autenticação do Claude Agent SDK | Login da assinatura do Claude Code, via SDK, sem `ANTHROPIC_API_KEY` (resposta livre do usuário: "rode em background o Claude Code via prompt e use o login de assinatura"). Risco: a página legal da Anthropic indica API key para produtos distribuídos com o SDK; conferir antes de distribuir o .exe |
| 2026-12-10 | F1-T06 | Integração asyncio + Qt | `qasync` (resposta livre do usuário: "qasync"); PySide6 passa a ser dependência de execução |
| 2026-12-10 | F2-T02 | Técnica para desenhar o rosto | Primeiro: ShaderEffect/OpenGL. Revisto na mesma tarefa, porque o shader por pixel não cabe em 60 fps com 300 nós e ~700 conexões: QSGGeometry em OpenGL (resposta do usuário, recomendada) |
| 2026-12-10 | F2-T02 | Aparência e técnica do rosto (pedido do usuário, com imagem de referência) | Malha densa de cabeça com orelhas, olhos com íris, nariz e lábios (344 nós no normal, 117 no leve; tetos 500 e 160). Desenho com `QQuickPaintedItem`/`QPainter`: no PySide6 os nós de `QSGGeometry` criados em Python eram apagados pelo Qt e o rosto não aparecia |
| 2026-12-10 | rosto (pedido do usuário) | Novo visual do rosto, com referências (HTML/CSS e imagens da cena do filme) | Rosto Matrix: chuva de código densa em que o rosto surge da própria chuva (figura 3D iluminada; olhos e boca na sombra), com brilho difuso. Substitui a malha neural; estados, amplitude e modo leve mantidos (grade de 128 x 56 no normal, 80 x 32 no leve). Composição com numpy, que passa a ser dependência direta. Uma primeira versão (chuva recortada numa silhueta, com olhos e boca desenhados) foi recusada pelo usuário |
| 2026-12-10 | rosto (pedido do usuário) | Figura do rosto, com foto de referência (um ator de filme, repositório público) | Mordomo idoso original, modelado em código a partir dos traços da foto (cabelo grisalho para trás, óculos redondos, nariz longo, meio sorriso, smoking com gravata preta). A foto não entra no repositório e o rosto do ator não é reproduzido |
| 2026-12-10 | rosto (pedido do usuário) | Rosto final, com código QML do usuário | As versões em chuva de código e o globo foram recusados. Rosto em rede neural desenhado pelo usuário (Canvas QML), integrado com o estado novo `listening` (microfone gravando, com o volume do microfone), além de repouso, pensando e falando; uma cor por estado. O desenho em Python (`ui/face/`) foi removido |
| 2026-12-10 | rosto (pedido do usuário) | Melhorar o rosto com a receita em NumPy/Matplotlib do usuário | Malha neural densa (481 neurônios, 7848 sinapses) gerada em `qml/faceMesh.js` com semente fixa, sem NumPy nem Matplotlib no app. A boca, os olhos e as sobrancelhas da própria malha se movem; uma onda de brilho mostra o estado. Mantidos os quatro estados, as cores e as entradas (estado, volume, modo leve) |
| 2026-12-10 | rosto (pedido do usuário) | A malha em elipse "não é um rosto, é um ovo" | Contorno de cabeça de verdade (têmporas, maçãs, mandíbula, queixo, orelhas, pescoço e ombros) e traços desenhados como linhas fortes (olhos amendoados, nariz, lábios com arco do cupido, sulcos). Nós internos espalhados sem amontoar, cada um ligado aos 5 vizinhos mais próximos (518 neurônios, 1541 sinapses) |
| 2026-12-10 | rosto (pedido do usuário) | Melhorar o rosto com um efeito de avatar tecnológico (podia sair do pedido) | Pesquisa: não há biblioteca Python pronta; opções com o que já vem no PySide6. Usuário escolheu a **esfera de energia** (partículas, núcleo, anéis em órbita, malha) em `qml/EnergyOrb.qml`, no lugar da cabeça em rede neural |
| 2026-12-10 | rosto (pedido do usuário) | Boca formando cada som: quando e com quê | Já nesta mudança. Em vez do Rhubarb Lip Sync (programa à parte, pensado para inglês, atrasa a fala), os **fonemas da própria Piper** (`include_alignments`, pacote `onnx`), em português e sem atraso. Na esfera, os sons aparecem num **anel de voz** no centro; a voz do Windows continua só com o volume |
| 2026-12-10 | rosto (pedido do usuário) | Ajustes da esfera | Sem anéis em órbita, partículas, malha nem linha de contorno; esfera fluida com volume (luz, sombra, reflexo e brilho de borda) e correntes de luz. O anel de voz virou uma linha difusa e larga nas bordas e forte no meio, que ondula com cada som |
| 2026-12-10 | setup | Terceiro motor (pedido do usuário) | Gemma 4 local (família aberta do Google, licença Apache 2.0) como terceiro motor, com os mesmos poderes e restrições dos outros |
| 2026-12-10 | F3-T08 | Como rodar o Gemma 4 no PC | Ollama (Recomendado): app separado com API local e chamada de ferramentas; o modelo não entra no .exe |
| 2026-12-10 | F3-T06 | Papel do Gemma no modo `auto` | Último recurso (Recomendado): Claude → Gemini → Gemma; também pode ser o motor único escolhido nas configurações |
| 2026-12-10 | F3-T08 | Tamanho padrão do Gemma | E4B, configurável (Recomendado): roda em notebook comum; E2B, 26B ou 31B pelo `gemma_model` |
| 2026-12-10 | F3-T06 | Troca em `auto` ao sofrer erro comum, não só cota | Claude → Gemini → Gemma troca também em `EngineUnavailable` (ex.: sem login ou sem chave), conforme o texto revisado da tarefa; a troca não acontece depois de texto já entregue. Quem esgota a cota fica fora da ordem por `retry_after` |
| 2026-12-10 | Git | Estratégia de branches | `feat/<ID>-<slug>` empilhadas, um PR por tarefa (resposta do usuário; sobrescreve a branch única da sessão para este projeto) |
| 2026-12-10 | F6-T01 | Execução perdida | Rodar todas as perdidas em sequência, na ordem do horário, marcadas `perdida` no log (resposta do usuário) |
| 2026-12-10 | F6-T01 | Agenda | Diária, semanal, mensal ou por intervalo; 1 a 3 horários por dia nas três formas de horário fixo (resposta livre do usuário: "diária, semanal, mensal ou em intervalos; deve permitir configurar 2 ou 3 vezes no dia") |
| 2026-12-10 | F6-T01 | Passos de gravação e script em automação agendada | Aprovar na criação; qualquer mudança nos passos pede nova aprovação na tela; execuções agendadas não pedem confirmação (resposta do usuário, recomendada) |
| 2026-12-10 | F6-T04 | Como agendar | APScheduler dentro do app, enquanto o Jarbas está aberto (resposta do usuário, recomendada). Sem Agendador do Windows: a regra 8 da constituição continua valendo |
| 2026-12-10 | F6-T06 | Automação de exemplo | Relatório semanal salvo em pasta local, segunda às 8h, sem rede nem credencial (resposta do usuário, recomendada) |
| 2026-12-10 | F7-T01 | Por quanto tempo guardar os eventos brutos | Até o usuário apagar (resposta do usuário, não a recomendada, que era 30 dias). O botão "apagar tudo" continua obrigatório; nada é apagado sozinho |
| 2026-12-10 | F7-T06 | Como coletar a navegação e qual navegador | Cópia do histórico local, só do período observado, guardando só o domínio (resposta do usuário, recomendada). Navegador: Google Chrome (resposta do usuário; a recomendação era Microsoft Edge). Sem extensão |
| 2026-12-10 | F7-T09 | Como encaixar no plano a ligação dos coletores ao app | Duas tarefas novas antes da FV: F7-T09 (ligar coletores, escolher fontes e pastas, com testes) e F7-T10 (checagem manual no Windows) (resposta do usuário, recomendada) |
| 2026-12-10 | F7-T09 | Como o usuário escolhe fontes e pastas | Na tela de observação, com caixa por fonte e seletor de pastas restrito às permitidas; a voz só liga e desliga (resposta do usuário, recomendada) |
| 2026-12-10 | F7-T10 | Abertura de arquivo no Windows | Manter o código e confirmar na checagem; se não funcionar, tirar "aberto" da spec (resposta do usuário, recomendada) |
| 2026-12-10 | F6-T07 | Fechar a F6 | Pedido do usuário ("termine a f06"): ligar as automações ao app, fazer a tela em QML e tratar fuso local e horário de verão. Os PRs empilhados #51 a #55 foram mergeados cada um na branch anterior e não chegaram à `main`; esta tarefa traz toda a cadeia para a `main` |
| 2026-12-10 | F3-T04 | Claude usa só o registro do Jarbas ou também ferramentas nativas? | Registro do Jarbas + nativas do Claude Code (resposta do usuário, não a recomendada; o CLAUDE.md diz 'mesmas regras para os dois motores', e o Gemini não terá as nativas) |
| 2026-12-10 | F3-T04 | Quais nativas liberar | Read, Glob, Grep, Edit, Write e Bash (resposta do usuário, marcadas as seis; Bash executa shell fora da lista fechada). Pré-aprovadas, sem pergunta de permissão |
| 2026-12-10 | F3-T05 | Modelo do Gemini no plano gratuito | Gemini 3.8 Flash (trocado de Gemini 4 Hydrogen pelo usuário durante F3-T07; resposta do usuário, em texto livre; não consegui consultar ai.google.dev para confirmar o id da API, que precisa ser verificado antes do uso real) |
| 2026-12-10 | F3-T04 | Nativas após a auditoria de segurança (risco alto) | Manter as nativas com confirmação na tela (resposta do usuário). Read, Glob e Grep só dentro das pastas permitidas; Edit, Write e Bash pedem confirmação; sem pasta permitida, nenhuma nativa roda. Chave do Gemini removida do ambiente. Risco residual: Bash herda o ambiente, então ANTHROPIC_API_KEY (se usada) fica visível a ele; exceção a registrar em security.md e CLAUDE.md antes do merge |
| 2026-12-10 | F3-T05 | Modelo e chave do Gemini, login do Claude | Tela de configurações com o id do modelo (sem padrão no código, guardado em config.toml), a chave da API (digitada, guardada no SQLite na tabela settings, por decisão do usuário) e a forma de autenticação do Claude (só mostrada). CLAUDE.md, security.md e constitution.md atualizados para permitir isso |
| 2026-12-10 | F4-T02 | Como ativar a escuta | Ambos, com o botão como padrão (resposta do usuário: "ambos. o botão, mas posso configurar para a palavra chave jarbas"). Push-to-talk por botão/atalho é o padrão; palavra "Jarbas" é opção configurável, desligada por padrão. O detector da palavra ainda não tem tarefa no plano |
| 2026-12-10 | F4-T02 | Escopo: botão e atalho | Sim, ligar botão e atalho agora (Recomendado; resposta do usuário). A tarefa listava só `capture.py`; a tela (`Main.qml`), `app.py` e o `pyproject.toml` (dependência `sounddevice`) também mudaram |
| 2026-12-10 | F4-T03 | Biblioteca de fala→texto | faster-whisper (Recomendado; resposta do usuário). Modelo carregado só de `models/` (sem download na transcrição); download por chamada explícita `download_model`. Tamanho padrão `small`, escolha minha: ajustável |
| 2026-12-10 | F4-T04 | Mecanismo de voz (texto→fala) | pyttsx3 com vozes do Windows (Recomendado; resposta do usuário). Voz pt-BR escolhida entre as instaladas; sem voz pt-BR, a fala usa a padrão e o backend avisa. Amplitude para o rosto vem do ritmo das palavras, não do áudio |
| 2026-12-10 | F4-T06 | Onde ligar a conversa por voz | Em `chat.py` e `Main.qml` (Recomendado; resposta do usuário). `ui/main_window.py` não existe e o `ChatController` já faz o papel da janela |
| 2026-12-10 | F4-T07 | Detector da palavra "Jarbas" | Vosk com gramática fechada (Recomendado; resposta do usuário). Offline, sem treino, modelo pequeno pt-BR (~50 MB) baixado de alphacephei.com para `<pasta de dados>/models` |
| 2026-12-10 | F4-T08 | Vozes Piper do Hugging Face (pedido do usuário) | Manter as quatro vozes pt-BR (faber, cadu, jeff, edresson) e deixar o usuário escolher nas configurações (resposta do usuário). Revê a decisão de F4-T04 |
| 2026-12-10 | F4-T08 | Licença GPL-3.0 do `piper-tts` | Aceitar o piper-tts GPL (Recomendado; resposta do usuário). Ao distribuir o `.exe`, o Jarbas fica sob GPL-3.0 e o código precisa ser oferecido; o repositório já é público |
| 2026-12-10 | F4-T08 | Voz do Windows (pyttsx3) | Manter como opção e reserva (Recomendado; resposta do usuário). Sem o modelo Piper baixado, a fala usa a voz do Windows |
| 2026-12-10 | F4-T08 | Como os modelos chegam ao computador | Botão "Baixar" nas configurações (Recomendado; resposta do usuário). Revisão fixa do `rhasspy/piper-voices` e SHA-256 conferido; nada vem no `.exe` |
| 2026-12-10 | F4-T08 | Voz padrão numa instalação nova | faber (resposta do usuário, não a recomendada, que era a voz do Windows até a escolha). Até ser baixada, a fala cai na voz do Windows |
| 2026-12-10 | F5-T01 | Como os widgets aparecem na tela | Painel dentro da janela principal, com cartões arrastáveis (Recomendado; resposta do usuário). Sem janelas flutuantes separadas do Qt |
| 2026-12-10 | F5-T07 | Shell do terminal embutido | PowerShell (Recomendado; resposta do usuário). Só o teclado do usuário escreve nele; voz e motores não |
| 2026-12-10 | F5 | Pendências para a F5 funcionar de ponta a ponta (relato do `/executar-plano`) | Novas tarefas F5-T09 a F5-T13 (pedido do usuário): ligação no app com thread da interface, tela do painel, tela de cada widget, configuração do pomodoro e terminal confirmado no Windows |
| 2026-12-11 | F8-T01 | Como o Jarbas usa teclado e mouse (pedido do usuário) | Ações fechadas (digitar, atalho permitido, clicar, rolar, clicar em elemento) com confirmação na tela e parada de emergência (resposta do usuário, recomendada) |
| 2026-12-11 | F8-T01 | Caminho do WhatsApp | App WhatsApp Desktop: link `whatsapp://send` e automação de janela para atender (resposta do usuário, recomendada). Sem API Business nem WhatsApp Web |
| 2026-12-11 | F8-T01 | Teams e Outlook: local ou nuvem | Local: Outlook clássico por COM e ligações do Teams por link + atalho de encerrar (resposta do usuário, recomendada). Sem Microsoft Graph; o novo Outlook fica fora |
| 2026-12-11 | F8-T01 | "Pesquisar em documento do Office online" | Buscar o termo dentro do documento já aberto no navegador, com `Ctrl+F` (resposta do usuário, recomendada) |
| 2026-12-11 | F8-T01 | Origem dos contatos | Contatos do Outlook clássico por COM (resposta do usuário; a recomendação era uma agenda própria no SQLite). WhatsApp usa o celular do contato no Outlook |
| 2026-12-11 | F8-T01 | Confirmação de envios, ligações, digitação e cliques | Sempre confirmar na tela (resposta do usuário, recomendada), para os três motores |
| 2026-12-11 | F8-T01 | Ler mensagens do Teams (pedido do usuário) | Microsoft Graph só para leitura de chats (`Chat.Read`, `User.Read`), com login por código de dispositivo (resposta do usuário, recomendada). Revê "sem Graph" apenas nesse ponto; pode exigir aprovação do administrador do tenant |
| 2026-12-11 | F8-T01 | Quais motores recebem conteúdo de e-mails e mensagens | Claude e Gemma, nunca o Gemini (resposta do usuário, recomendada). Exceção à regra 5 da constituição |
| 2026-12-11 | F8-T01 | Quais sites o Jarbas abre | Qualquer `http`/`https`, sem confirmação, com apelidos editáveis (resposta do usuário, recomendada) |
| 2026-12-11 | F8-T01 | O que entra no resumo de mensagens | Tudo desde o último resumo de cada fonte (resposta do usuário; a recomendação era não lidas das últimas 24 h) |
| 2026-12-11 | F8-T01 | Ler o Teams sem Graph (revisão pedida pelo usuário) | Ler na própria janela do Teams pela acessibilidade do Windows, abrindo cada chat não lido (resposta do usuário; a recomendação era só a lista de chats). Os chats abertos ficam lidos. Substitui a decisão do Graph: nenhum serviço de nuvem novo |
| 2026-12-11 | F8-T01 | Contatos do WhatsApp e do Teams (revisão pedida pelo usuário) | Cada app usa os próprios contatos: busca do WhatsApp Desktop e busca do Teams; Outlook só para e-mail (resposta livre do usuário) |
| 2026-12-11 | F3-T09 | Claude na rede da empresa (checagem manual no Windows) | A rede bloqueia `anthropic.com` e `api.anthropic.com` (TLS derrubado; `claude.ai` no navegador funciona). Usar o `claude.ai` do navegador como motor foi recusado (contorna o bloqueio e os termos de uso). O usuário escolheu manter o Claude configurado e desligável, e focar no Gemini e no Gemma |
| 2026-12-11 | F3-T09 | Seletor de motor com o Claude desligado | Esconder o Claude e passar o modo `claude` para `auto` (Recomendado; resposta do usuário) |
| 2026-12-11 | F3-T09 | Padrão de `claude_enabled` numa instalação nova | Ligado (Recomendado; resposta do usuário) |
| 2026-12-11 | F9-T01 | Modos do Jarbas (pedido do usuário) | Online com o Claude, pelo interruptor de F3-T09; offline com IA local pelo Ollama, que precisa ficar rápida num notebook sem GPU dedicada (i5-1145G7, Iris Xe, 16 GB) |
| 2026-12-11 | F9-T01 | Papel do Gemini | Só por escolha manual no seletor, fora da ordem automática (Recomendado; resposta do usuário) |
| 2026-12-11 | F9-T01 | Modelos locais (Qwen, Llama, Gemma) | Escolher pela medição no notebook: modelo principal e, se valer, um rápido (Recomendado; resposta do usuário). Revê "outros LLMs locais fora do escopo" |
| 2026-12-11 | F9-T01 | Motor de execução local | Ollama primeiro; comparar com llama.cpp/Vulkan só se a medição mostrar lentidão (Recomendado; resposta do usuário) |
| 2026-12-11 | F9-T11 | Revisão das decisões sobre o Gemini (pedido do usuário: "mude as minhas decisões para incluir o gemini") | O Gemini volta à ordem automática (Claude → Gemini → IA local) e passa a receber os resumos de e-mail e Teams. Revê F8-T01 ("nunca ao Gemini") e F9-T01 ("Gemini só manual"). Motivo: na rede do notebook, a API do Gemini é o único serviço de IA liberado (Anthropic, Ollama e Hugging Face bloqueados). Risco aceito: no plano gratuito, o Google pode usar o conteúdo enviado |
| 2026-12-11 | F9-T12 | Ferramentas do Claude Code para todos os motores (pedido do usuário: "pense em ferramentas substitutas... e coloque o bash nele") | Registro único ganha equivalentes de Glob, Grep, Edit e Bash para Claude, Gemini e IA local. Terminal: PowerShell (o Windows não traz bash; mesma escolha de F5-T07), com confirmação, nunca por voz |
| 2026-12-11 | F9-T13 | Servidor da IA local (o Ollama e o Hugging Face são bloqueados na rede do notebook; o Foundry Local funcionou) | Foundry Local no lugar do Ollama (Recomendado; resposta do usuário). Revê F9-T01 ("Ollama primeiro") e torna F9-T10 (llama.cpp) desnecessária por ora |
| 2026-12-11 | F9-T13 | Modelo local padrão | `qwen3-4b` (Recomendado; resposta do usuário). Medido: 2,9 GB, 9,1 s até a chamada de ferramenta, argumentos corretos com boas descrições, raciocínio desligado com `/no_think` |
| 2026-12-11 | F9-T13 | Ordem: motor local ou voz primeiro | Motor local pelo Foundry primeiro (Recomendado; resposta do usuário); voz pelo Whisper do Foundry depois |
| 2026-12-11 | F9-T14 | Próxima tarefa da IA local depois de F9-T13 | Descrever os parâmetros das ferramentas (Recomendado; resposta do usuário). Agentes em paralelo foram descartados neste notebook: uma só GPU integrada e pouca memória; o ganho de especialista com poucas ferramentas vem de F9-T06, por palavras-chave |
| 2026-12-11 | F9-T15 | O que a IA local faz depois que a ferramenta funciona | Responde logo: com todas as ferramentas da rodada certas, a rodada seguinte vai sem ferramentas (Recomendado; resposta do usuário). Pedido de várias etapas vira mais de um pedido; vale só para a IA local |
| 2026-12-11 | F9-T15 | Limite de tokens por rodada da IA local | 400 (Recomendado; resposta do usuário); resposta longa sai cortada |
| 2026-12-11 | F9-T16 | De onde vem a transcrição de voz (fala→texto) no notebook, onde o faster-whisper não baixa o modelo do Hugging Face | Whisper pelo Foundry Local (resposta do usuário). Passos da tarefa serão reescritos antes da implementação: depende de o notebook listar um modelo whisper e de confirmar a API de transcrição do Foundry |
| 2026-12-11 | F9-T06 | Próxima tarefa da IA local depois de F9-T15 | Ferramentas por assunto (Recomendado; resposta do usuário): a lista de 8 ferramentas custava cerca de metade do tempo da rodada |
| 2026-12-11 | Plano | Adaptar o restante do plano à configuração nova para o `/executar-plano` (Haiku) (pedido do usuário) | F9-T02 a F9-T10 reescritas para o Foundry Local, com passos, arquivos e testes explícitos; F9-T16 nova (fala→texto na rede do notebook, com pergunta); AC004, AC005, AC008 e AC009 da spec `offline-mode` revistos (sem `keep_alive` e `num_ctx`); F9-T10 passa a perguntar se é cancelada. PRs do `/executar-plano` passam a ter base `main`, porque PRs com base em branch de feature foram mergeados fora da `main` |
| 2026-12-11 | F8-T04 | Biblioteca de teclado e mouse | pyautogui (Recomendado; resposta do usuário). Parada de emergência no canto da tela; dependência nova em `pyproject.toml` |

## 8. Estratégia de testes

| Fase | O que testar | Tipo |
|---|---|---|
| F1 | Configuração, motores (SDK simulado), chat, migrações, build | Unidade, pytest-qt, build (Windows) |
| F2 | Grafo de nós, estados, reação ao chat | pytest-qt offscreen |
| F3 | Registro, escopo de arquivos, scripts, Gemini e IA local simulados, troca de motor | Unidade, segurança (caminhos e argumentos maliciosos) |
| F4 | Captura, transcrição, voz, comandos, fluxo completo | Unidade com fakes; integração `model` com Whisper |
| F5 | Cada widget e comandos por voz | pytest-qt |
| F6 | Modelo, executor, agendador com relógio simulado | Unidade |
| F7 | Sessão, coletores com fontes simuladas, agregador sem dados sensíveis | Unidade, privacidade |
| F9 | Ordem online/offline, comandos fixos no texto, pedidos enviados ao Foundry Local (cliente `httpx` simulado), filtro de ferramentas, script de medição com cliente simulado | Unidade, pytest-qt; medição real manual no Windows |

Sem meta de cobertura: cada tarefa entrega o teste do seu critério de aceite. Testes nunca chamam APIs reais nem leem dados reais. Marcadores: `windows` (só roda no Windows) e `model` (exige modelo de voz baixado).

## 9. Riscos e mitigação

| Risco | Impacto | Probabilidade | Plano de ação |
|---|---|---|---|
| Custo de tokens / limite do Claude esgotado | Alto | Alta | Script antes de LLM; troca automática para o Gemini (F3-T06) |
| Limites e termos do Gemini gratuito (cota baixa; dados podem ser usados pelo Google) | Médio | Alta | Indicador do motor ativo; mapeamento envia só resumo; conferir os termos atuais do Google |
| Gemma local fraco ou lento em PC comum (o vídeo de referência testou um LLM local e achou o resultado fraco) | Médio | Alta | Só entra como último recurso; padrão E4B, configurável para 26B/31B com placa de vídeo; aviso na interface ao trocar para ele |
| Foundry Local não instalado, parado ou sem o modelo | Baixo | Alta | `EngineUnavailable` com instrução em pt-BR; o roteador segue com os outros motores |
| Termos de uso do Agent SDK com login da assinatura | Médio | Incerta | Decisão explícita em F1-T05; conferir a documentação da Anthropic |
| Hardware intermediário com Whisper e rosto animado | Médio | Média | Modelos de voz pequenos; modo leve (F2-T05) |
| Pouca experiência em Rust | — | — | Não se aplica mais: a stack mudou para Python |
| Integração asyncio + Qt travando a interface | Alto | Média | Decisão em F1-T06; regra de não bloquear a thread da interface; testes pytest-qt |
| Prompt injection ou voz mal transcrita disparando ação | Alto | Média | Lista fechada, escopo de pastas, confirmação para ações irreversíveis, `security-auditor` |
| Privacidade do mapeamento de ações | Alto | Média | Coleta só sob demanda, indicador visível, dados locais, resumo sem dados sensíveis, retenção (F7-T01) |
| Pilha de PRs: mudança num PR de baixo exige rebase dos de cima | Médio | Alta | Revisar e mergear de baixo para cima; tarefas pequenas; corrigir na branch de origem e rebasear a pilha |
| Limpeza remover algo ainda usado (imports dinâmicos, QML por nome, spec do PyInstaller) | Alto | Média | Checagem de usos dinâmicos, commits por categoria e reversão automática se a validação quebrar |
| Testes só de Windows não rodam fora do Windows | Médio | Alta | Marcador `windows`; rodar a suíte completa no Windows antes de mergear |

## 10. Definição de pronto

Uma tarefa está pronta quando:
1. O que a tarefa descreve foi implementado, e nada além disso.
2. O critério de aceite passa e a verificação padrão (Ruff, formatação, mypy, pytest) passa.
3. Testes não chamam APIs reais nem leem dados reais.
4. Decisões tomadas estão registradas na seção 7.
5. A tarefa está marcada `- [x]` no mesmo commit.
6. O PR está aberto, empilhado sobre o PR anterior, com o que mudou, como verificar e o resultado dos testes.

## 11. Cronograma

Sem prazo fixo.

| Fase | Início | Fim |
|---|---|---|
| F1 | [PREENCHER] | [PREENCHER] |
| F2 | [PREENCHER] | [PREENCHER] |
| F3 | [PREENCHER] | [PREENCHER] |
| F4 | [PREENCHER] | [PREENCHER] |
| F5 | [PREENCHER] | [PREENCHER] |
| F6 | [PREENCHER] | [PREENCHER] |
| F7 | [PREENCHER] | [PREENCHER] |
| F9 | [PREENCHER] | [PREENCHER] |
| FV | [PREENCHER] | [PREENCHER] |

## 12. Próximos passos

Ordem esperada do `/executar-plano` (Haiku) a partir de agora, depois do merge do PR da F9-T06:

1. **F9-T02:** método `probe` e script de medição.
2. **F9-T03:** comandos fixos no texto digitado.
3. **F9-T04:** histórico curto, prefixo estável e "IA local · <modelo>".
4. **F9-T07:** limite de tentativas depois de erro.
5. **F9-T05:** dica do automático e avisos.
6. **F9-T16:** fala→texto na rede do notebook (pergunta a fonte).
7. **F9-T08** (usuário, no notebook): medição; depois F9-T09 e F9-T10 conforme a decisão.
8. Checagens manuais pendentes: F7-T10 e F8-T11.
9. Fase final com `/validar-e-limpar` (Sonnet).
