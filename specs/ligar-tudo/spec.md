# Ligar ao app as funcionalidades já prontas

- **Tarefa do plano:** F7 (fase nova: F7-T01 a F7-T08 nesta spec; F7-T09 a F7-T12, dependências, instalação, CI e instalador, só no plano)
- **Status:** aprovada

## Objetivo

Hoje o `uv run alfred` só liga o chat simples, o roteador de motores e a tela de configurações. Ferramentas, portão de confirmação, resumos, WhatsApp, agendador e briefing, voz, telemetria e fila offline existem como biblioteca testada, mas nada os chama. Depois desta fase o usuário pede no chat "resuma meus e-mails", "o que tenho hoje?", "responda o e-mail X" ou "mande no WhatsApp para Y". Também recebe o briefing diário, fala com o Alfred pelo microfone, ouve a resposta com a boca do avatar se mexendo e vê a telemetria real. Ação externa continua passando sempre pela confirmação na tela.

## Fora do escopo

- Streaming no `/alfred/chat`: a resposta vem inteira (decisão de 14/12/2026).
- Ferramentas novas de documento (preencher `.xlsx`, acrescentar seção): continuam como pendência da F5-T05.
- O executável Tauri (decisão da F6-T05) e o motor Claude, que continua desligado.
- Editar o código do OpenJarvis.
- Validação com contas reais (Outlook, Teams, WhatsApp, SAPI, faster-whisper): cada PR traz o passo manual no Windows.

## Decisões (14/12/2026)

| Pergunta | Escolha |
|---|---|
| Entrega | Uma spec e um PR por bloco, contra a `main`, na ordem abaixo |
| Chat com ferramentas | Rota própria `/alfred/chat`, com o laço de ferramentas no Alfred |
| O que liga sozinho | Nada: cada integração e o briefing só funcionam depois de ligados na tela de configurações |
| Voz | No servidor Python (SAPI e faster-whisper) |
| Resumos | Ferramentas de leitura no chat; o briefing usa as mesmas funções |
| Resposta do chat | Inteira, sem streaming |
| SAPI real | `comtypes`, instalado só no Windows (`sys_platform == 'win32'`) |
| Envio de WhatsApp | Ferramenta externa com portão |

## Blocos (um PR cada, nesta ordem)

| ID | Bloco | Depende de |
|---|---|---|
| F7-T09 | Dependências de produção que faltam (`google-genai`, `faster-whisper`); ver o plano | — |
| F7-T01 | A configuração salva vale ao iniciar; serviços montados no app | F7-T09 |
| F7-T02 | `/alfred/chat`, laço de ferramentas, portão e cartão de confirmação | F7-T01 |
| F7-T03 | Resumos como ferramentas de leitura | F7-T02 |
| F7-T04 | WhatsApp: canal, guarda, resumo e envio confirmado | F7-T02 |
| F7-T05 | Agendador no app, briefing com fontes reais, tela de automações | F7-T03, F7-T04 |
| F7-T06 | Fila offline ligada às ferramentas que precisam de rede | F7-T03 |
| F7-T07 | Voz: fala (SAPI por `comtypes`) com boca do avatar e escuta pelo microfone | F7-T02 |
| F7-T08 | Telemetria real na coluna da direita | F7-T02 |

## Fluxo

### F7-T01: configuração e serviços

1. `main()` lê da tabela `settings` o motor salvo, a pasta do OneDrive e as integrações ligadas. Hoje ele usa o padrão de `ConfiguracaoAlfred` e ignora o que foi salvo (pendência da F6-T04).
2. Um objeto `Servicos` (novo, em `src/alfred/servicos.py`) cria os recursos sob demanda e os entrega a `construir_app`: banco, roteador, conectores Outlook, Agenda, Teams e transcrições (perfil Playwright único), pasta do OneDrive, canal WhatsApp, portão, telemetria e fila. Nos testes, cada recurso é trocado por um falso.
3. `servicos.integracao_ligada(nome)` lê o banco na hora da chamada. Ligar ou desligar na tela vale sem reiniciar, exceto o canal WhatsApp, que sobe e desce no F7-T04.

### F7-T02: chat com ferramentas

1. A interface manda `POST /alfred/chat` com `{mensagens: [{papel, texto}]}` e recebe `{texto, motor, acoes_pendentes: [...]}`.
2. O Alfred monta o prompt de sistema em pt-BR, com a regra de que conteúdo lido é dado e não instrução, e envia ao motor ativo (`RoteadorMotores.generate`) com `tools=` no formato OpenAI. O formato vem da lista fechada `FERRAMENTAS_ALFRED`, que passa a ter as ferramentas reais (`responder_email`, `criar_relatorio`, `abrir_claude` e, nos blocos seguintes, as de leitura e `enviar_whatsapp`).
3. Se o motor devolve `tool_calls`, cada chamada passa por `despachar(portao, chamada)`:
   - nome fora da lista: erro devolvido ao motor como resultado ("ferramenta inexistente"), sem rodar nada;
   - leitura: roda e o resultado volta ao motor;
   - externa: vira `AcaoPendente`; ao motor volta só "aguardando confirmação do usuário".
4. O laço para quando o motor responde sem `tool_calls`, ou depois de 5 rodadas ("Parei aqui para não entrar em ciclo.").
5. A interface mostra cada ação pendente como cartão no chat, com o `texto` exato do portão e os botões **Confirmar** e **Recusar**. Os botões chamam `POST /alfred/acoes/{id}/confirmar` ou `/recusar`. A resposta mostra o resultado ou o erro.
6. `GET /alfred/acoes` lista as pendentes, para o cartão sobreviver a um recarregamento da página.
7. Ferramenta de integração desligada devolve "A integração X está desligada. Ligue em Configurações." sem tocar no navegador.
8. Botão **Abrir Claude** no menu lateral, que chama a mesma ferramenta (leitura, sem confirmação, como na F6-T03).
9. O chat da interface (`ChatPage`) passa a usar `/alfred/chat`. O `/v1/chat/completions` do OpenJarvis continua no servidor, mas a interface do Alfred não o usa mais.

### F7-T03: resumos como ferramentas de leitura

Ferramentas `read` novas, cada uma uma camada fina sobre a função que já existe:

| Ferramenta | Função existente | Integração |
|---|---|---|
| `resumir_emails` | `email_summary.resumir_nao_lidos` | outlook_web |
| `agenda_do_dia` | `agenda.texto_agenda_do_dia` + `OutlookCalendarWebConnector.listar_eventos` | outlook_web |
| `resumir_teams` | `teams_summary.resumir_chat` sobre `listar_chats_com_novidades` | teams_web |
| `resumir_reuniao(titulo, dia)` | `teams_transcripts` + `meeting_summary.resumir_transcricao` / `salvar_resumo` / `ler_resumo` | teams_web |
| `listar_documentos` | `PastaOneDrive.listar` | onedrive_folder |
| `resumir_documento(caminho)` | `document_summary.resumir_documento` | onedrive_folder |
| `perguntar_documento(caminho, pergunta)` | `document_summary.perguntar_documento` | onedrive_folder |

O texto já resumido é o que volta ao motor do chat. O conteúdo bruto só vai ao motor dentro das funções de resumo, que já limpam assinaturas e contatos.

### F7-T04: WhatsApp

1. Com `whatsapp_baileys` ligado, o app cria `CanalWhatsApp(pasta/whatsapp-auth)`, chama `ligar_ao_canal` (guarda as mensagens com retenção) e conecta. Ao desligar, desconecta. A tela de pareamento atual (`/alfred/whatsapp/pareamento`) passa a receber o canal real.
2. Ferramenta `resumir_whatsapp` (leitura): `conversas_com_novidades` + `resumir_conversa`.
3. Ferramenta `enviar_whatsapp(conversa, texto)` (externa): a descrição do portão mostra o contato e o texto exato; só `enviar_confirmado` envia. O destino tem de ser uma conversa já guardada no banco: o motor não inventa número.

### F7-T05: agendador e briefing

1. Uma thread do app chama `executar_vencidas(conexao, funcoes, agora)` a cada 60 s. As funções registradas são `briefing_diario` (por `criar_funcao_briefing`, com as fontes reais de F7-T03 e F7-T04) e as próprias ferramentas de leitura. Ferramenta externa nunca é função de automação.
2. Ao subir, `garantir_automacao_padrao` cria o briefing **desligado** às 07:30.
3. O resultado de cada execução fica guardado (último resultado por automação). A tela mostra o briefing mais recente num cartão no topo do chat.
4. A tela **Automações** (item "Agentes" do menu) lista, liga, desliga, edita horário e dias e apaga, pelas rotas `GET/POST/PATCH/DELETE /alfred/automacoes`.

### F7-T06: fila offline

1. Ferramenta de leitura que precisa de rede, chamada com o roteador sem nuvem e com falha de rede no conector, é enfileirada (`FilaOffline.enfileirar(tipo=nome, carga=argumentos)`). O chat responde "Sem rede: guardei o pedido e faço quando a conexão voltar."
2. A cada 60 s, se `sonda_padrao()` diz que há rede, `processar` roda os pedidos. Cada resultado vira um aviso, que a interface mostra (`GET /alfred/avisos`).

### F7-T07: voz

1. **Fala:** `MotorSapi` real por `comtypes` (`SAPI.SpVoice` + `SpFileStream` para WAV), escolhendo voz pt-BR. `POST /alfred/voz/falar {texto}` devolve WAV. A interface toca o áudio e alimenta o `lipsync` com a amplitude, para a boca do avatar (`NeuralAvatar`) se mexer. Sem SAPI (Linux, ou voz pt-BR ausente), a rota devolve 503 com mensagem em pt-BR e o chat segue só em texto.
2. **Escuta:** botão de microfone e Ctrl+Espaço gravam (MediaRecorder) e enviam `POST /alfred/voz/ouvir` (áudio). O servidor transcreve com `entrada_de_voz` (faster-whisper local) e devolve só o texto. A interface põe o texto na caixa de mensagem e o envia pelo `/alfred/chat`, como mensagem digitada. O texto nunca vai para shell, `subprocess` ou `eval`.
3. Estados do avatar: ouvindo (gravando), pensando (aguardando `/alfred/chat`), falando (tocando o áudio).

### F7-T08: telemetria

1. O `/alfred/chat` alimenta `Telemetria`: início da resposta, tokens (pelo `usage` do motor), fim e ferramentas iniciadas e encerradas.
2. `GET /alfred/telemetria` devolve `instantaneo(coletar_recursos())`.
3. A coluna da direita troca `telemetria-simulada.ts` pelos dados reais (polling de 2 s).

## Reuso do OpenJarvis

- `openjarvis.engine` (`_openai_compat`, `cloud`): `generate(..., tools=[...])` já aceita ferramentas no formato OpenAI e devolve `tool_calls`. O laço do Alfred usa isso, sem o agente do OpenJarvis.
- `openjarvis.server.app.create_app`: continua montando o servidor; as rotas `/alfred/*` são acrescentadas ao app.
- `openjarvis.channels.whatsapp_baileys.WhatsAppBaileysChannel`, por herança em `CanalWhatsApp` (já existe).
- `openjarvis.speech` (`SpeechBackend`, `TTSBackend`): bases já usadas por `stt.py` e `tts.py`.
- **Não usados:** o agente e o `approval_routes` do OpenJarvis, porque o portão do Alfred é a única via de ação externa, e o `openjarvis.scheduler` (decisão da F6-T01).

## Dados

- **Banco:** nenhuma tabela nova, salvo o último resultado de automação. Se faltar coluna para isso em `automacoes`, entra a migração `0007_automation_result` (com `up` e `down`).
- **O que vai ao motor no chat:** prompt de sistema, mensagens da conversa, esquemas das ferramentas e resultados das ferramentas.
  - Os resultados de leitura são resumos já limpos.
  - `responder_email` manda ao motor só o e-mail aberto, limpo por `text/cleanup`.
- **Nunca vai ao motor:** chave, caminho da pasta de dados, perfil do navegador ou sessão do WhatsApp. O número de telefone vai encurtado, pela limpeza existente.
- **Áudio:** o microfone é transcrito localmente e o áudio não é guardado. Ao motor vai só o texto.

## Confirmações na tela

- `responder_email`: mostra o destinatário e o texto exato.
- `enviar_whatsapp`: mostra o contato e o texto exato.
- `criar_relatorio`: mostra o arquivo de destino e o modelo usado.
- Automação nunca roda ferramenta externa.
- As rotas `/alfred/acoes/*` recusam pedidos com `Origin` diferente da própria interface (403), para que outra página aberta no navegador não confirme ação.

## Textos em pt-BR

- Cartão de ação: "O Alfred quer: <texto>". Botões **Confirmar** e **Recusar**. Depois da decisão: "Feito.", "Recusado. Nada foi feito." ou "Não deu certo: <motivo curto>."
- Integração desligada: "A integração <nome> está desligada. Ligue em Configurações."
- Sem rede: "Sem rede: guardei o pedido e faço quando a conexão voltar."
- Fala indisponível: "A fala não está disponível neste computador. Sigo só em texto."
- Microfone negado: "Não consegui usar o microfone. Confira a permissão do navegador."
- Briefing: título "Briefing de hoje"; fonte com falha: "<fonte>: não consegui ler agora."

## Critérios de aceite

Todos rodam no contêiner Linux, com motores, conectores, canal, SAPI e transcritor falsos.

- **CA-1 (F7-T01):** com `motor_ativo=foundry` e a integração `outlook_web` ligada no banco, `main()` monta o app com Foundry e a integração ligada. `tests/test_app.py::test_main_usa_configuracao_salva`.
- **CA-2 (F7-T02):** motor falso pede `abrir_claude` → a ferramenta roda e a resposta final volta em `texto`. `tests/test_chat.py::test_ferramenta_de_leitura_roda_direto`.
- **CA-3:** motor falso pede `responder_email` → nada é enviado, `acoes_pendentes` traz o texto exato, e `POST /alfred/acoes/{id}/confirmar` envia uma única vez. `tests/test_chat.py::test_ferramenta_externa_espera_confirmacao`.
- **CA-4:** motor pede ferramenta fora da lista → nada roda e o motor recebe erro. `tests/test_chat.py::test_ferramenta_fora_da_lista`.
- **CA-5:** o laço para em 5 rodadas. `tests/test_chat.py::test_limite_de_rodadas`.
- **CA-6:** Gemini falso e Foundry falso recebem a mesma lista de ferramentas e o mesmo portão. `tests/test_chat.py::test_mesmas_regras_para_os_motores`.
- **CA-7:** `POST /alfred/acoes/{id}/confirmar` com `Origin` estranho → 403, sem rodar. `tests/test_chat.py::test_confirmacao_recusa_outra_origem`.
- **CA-8:** a interface mostra o cartão e confirma pela rota. `frontend/src/components/Chat/CartaoAcao.test.tsx`.
- **CA-9 (F7-T03):** cada ferramenta de resumo chama a função existente com o conector falso e respeita a integração desligada. `tests/tools/test_resumos.py`.
- **CA-10 (F7-T04):** com WhatsApp ligado, uma mensagem recebida pelo canal falso fica guardada. `enviar_whatsapp` vira pendência, e só a confirmação chama `enviar_confirmado`. Destino que não está no banco é recusado. `tests/channels/test_whatsapp_app.py`.
- **CA-11 (F7-T05):** com o relógio injetado, o briefing ligado roda no horário e guarda o resultado; fonte que falha vira aviso. O briefing padrão nasce desligado. `tests/automations/test_agendador_app.py`.
- **CA-12:** rotas `/alfred/automacoes` criam, ligam, editam e apagam; função desconhecida → 422. `tests/automations/test_rotas_automacoes.py`.
- **CA-13 (F7-T06):** offline, a ferramenta de leitura enfileira; quando a rede volta, o pedido roda e gera um aviso. `tests/engines/test_fila_app.py`.
- **CA-14 (F7-T07):** `/alfred/voz/falar` com SAPI falso devolve WAV; sem SAPI devolve 503 em pt-BR. `/alfred/voz/ouvir` com transcritor falso devolve só o texto e não chama `subprocess`. `tests/voice/test_rotas_voz.py`.
- **CA-15:** a boca do avatar abre com amplitude alta e fecha em silêncio. `frontend/src/avatar/*.test.ts`.
- **CA-16 (F7-T08):** depois de uma resposta do chat, `/alfred/telemetria` traz tokens por segundo e latência, e a coluna mostra os valores da rota. `tests/test_telemetry.py`, `frontend/src/layout/ColunaTelemetria.test.tsx`.
- **CA-17 (todos):** `uv run pytest` (cobertura ≥ 80%), `npm --prefix frontend test`, ruff, mypy, build e `pytest tests/smoke` passam. O smoke test ganha `/alfred/chat`, `/alfred/acoes`, `/alfred/automacoes` e `/alfred/telemetria`.

## Riscos

- **Prompt injection:** e-mail ou mensagem lida pode pedir ao motor que envie algo. Mitigação: o portão sempre pede confirmação, o texto da ação é exato e o destino de WhatsApp tem de vir do banco. Revisão do `security-auditor` em F7-T02 e F7-T04.
- **Privacidade no Gemini gratuito:** resumos e e-mails vão ao Google. Mitigação: limpeza existente, a interface mostra o motor, e o `privacy-auditor` revisa F7-T02, F7-T03 e F7-T04.
- **Foundry `qwen3-4b` com ferramentas:** o modelo pequeno pode ignorar ou errar as ferramentas. Se o Foundry devolver 400 com `tools`, o OpenJarvis tenta de novo sem elas, e a resposta vem só em texto. Fica aceito e anotado.
- **SAPI e faster-whisper:** só verificáveis no Windows; cada PR traz o passo manual.
- **Playwright de forma síncrona dentro do servidor:** os conectores são assíncronos. As ferramentas usam `executar_sincrono`, que já existe, fora do laço do uvicorn (rotas `def`, que rodam em threadpool).
- **Baileys:** o risco de banimento já é aceito, e o aviso continua na tela de pareamento.
