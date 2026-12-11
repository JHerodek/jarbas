# Controle do PC e apps de escritório — spec

- **Tipo:** feature
- **Status:** rascunho
- **Tarefas no plano:** F8-T01 a F8-T11

## Objetivo

Permitir que o Jarbas, quando pedido por texto ou voz, use o teclado e o mouse do usuário e opere os apps do dia a dia no Windows: abrir pastas e documentos do Office, abrir sites, dar play e pause e fechar o navegador, resumir e-mails e mensagens do Teams, mandar e-mail pelo Outlook, iniciar e encerrar ligações no Teams, mandar mensagem e atender chamada no WhatsApp, e procurar um termo dentro de um documento do Office aberto no navegador. Tudo pela lista fechada do registro de ferramentas e com confirmação na tela para o que não tem volta.

## Escopo

- **Dentro:**
  - Teclado e mouse por **ações fechadas**: digitar texto, apertar um atalho de uma lista permitida, mover e clicar num ponto da tela, rolar, clicar num elemento de janela achado pela acessibilidade do Windows. Parada de emergência.
  - Abrir pastas e arquivos (incluindo `.docx`, `.xlsx`, `.pptx`) **só dentro das pastas permitidas**, com o programa padrão do Windows.
  - Contatos **de cada app** (decisão do usuário, F8-T01): e-mail usa os contatos do Outlook clássico (COM); WhatsApp procura o nome na busca do próprio WhatsApp Desktop; Teams procura o nome na busca do próprio Teams.
  - E-mail pelo **Outlook clássico** (COM): escrever e enviar, com anexo opcional de pasta permitida.
  - **Teams**: procurar a pessoa na busca do app, abrir o chat e iniciar ligação (áudio ou vídeo); encerrar a ligação atual pelo atalho do Teams. Tudo por automação de janela.
  - **WhatsApp Desktop**: procurar o contato na busca do app, abrir a conversa e enviar mensagem; atender e recusar chamada recebida. Tudo por automação de janela.
  - **Office online**: procurar um termo no documento aberto no navegador (foca a janela, `Ctrl+F`, digita o termo).
  - **Navegador**: abrir qualquer endereço `http`/`https` no navegador padrão, com apelidos editáveis ("YouTube" → `https://www.youtube.com`); play e pause pela tecla de mídia do Windows; fechar o navegador.
  - **Resumo de mensagens**: ler e-mails da caixa de entrada do Outlook clássico (COM) e mensagens dos chats não lidos do Teams (**lidas na própria janela do app**) recebidos **desde o último resumo** e entregar um resumo curto.
- **Fora:**
  - Microsoft Graph, Azure/Entra, WhatsApp Business API ou qualquer serviço de nuvem novo (decisões do usuário, F8-T01).
  - Mandar conteúdo de e-mail ou mensagem ao Gemini.
  - "Novo Outlook" (não tem COM). O Jarbas avisa e não tenta outro caminho.
  - Ler conversas do WhatsApp; ler canais do Teams (só chats); responder ou apagar mensagens a partir do resumo; capturar tela para o motor; gravar áudio de ligações.
  - Abrir endereços que não sejam `http`/`https` (`file:`, `javascript:`, `data:`, protocolos de app) pela ferramenta de sites.
  - Teclado e mouse livres, sem lista fechada; atalhos de sistema (ver Segurança).
  - Abrir arquivo ou pasta fora das pastas permitidas.
  - macOS e Linux.

## Histórias de usuário

- Como usuário, quero dizer "Jarbas, abre a planilha de orçamento" para que ele abra o arquivo no Excel.
- Como usuário, quero dizer "abre a pasta Relatórios" e ver a pasta aberta no Explorador.
- Como usuário, quero dizer "manda um e-mail para a Ana dizendo que a reunião mudou para as 15h" e conferir destinatário e texto antes de enviar.
- Como usuário, quero dizer "liga para o Carlos no Teams" e "encerra a ligação".
- Como usuário, quero dizer "manda no WhatsApp para a Bia: chego em 10 minutos" e "atende o WhatsApp".
- Como usuário, quero dizer "procura 'prazo' no documento aberto" com um Word online aberto no navegador.
- Como usuário, quero pedir "clica em Salvar" ou "digita meu endereço" e ver a ação antes de ela acontecer.
- Como usuário, quero dizer "abra o YouTube" e ver o site aberto; "pausa" e "play" para controlar o vídeo; "feche o navegador" para fechá-lo.
- Como usuário, quero dizer "resume meus e-mails" ou "resume minhas mensagens do Teams" e ouvir o que chegou desde o último resumo.
- Como usuário, quero interromper qualquer ação de teclado e mouse jogando o mouse no canto da tela.

## Comportamento

### Fluxo comum

1. O pedido chega por texto ou voz ao motor ativo (Claude, Gemini ou Gemma).
2. O motor escolhe uma ferramenta da lista fechada (abaixo). Nada de shell, `eval` ou comando livre.
3. A ferramenta resolve localmente o que precisa (contato, caminho, janela) **sem mandar ao motor** e-mail, telefone ou caminho completo resolvidos.
4. Ferramentas marcadas **confirma** mostram um resumo na tela (e falam o resumo, se o pedido veio por voz). Só executam depois do botão **Sim**. Sem resposta em 30 segundos, cancelam.
5. O Jarbas responde em 1 a 3 frases dizendo o que fez ou por que não fez.

### Ferramentas novas (lista fechada)

| Ferramenta | O que faz | Confirma? |
|---|---|---|
| `open_path(path)` | Abre pasta ou arquivo de pasta permitida com o programa padrão | Não |
| `find_documents(name, kind)` | Procura por nome arquivos `word`/`excel`/`powerpoint`/`pdf`/`any` nas pastas permitidas; devolve nomes relativos | Não |
| `type_text(text)` | Digita o texto na janela em foco | Sim |
| `press_keys(combo)` | Aperta um atalho da lista permitida (ex.: `ctrl+s`, `enter`, `esc`) | Sim |
| `mouse_click(x, y, button, double)` | Move e clica num ponto da tela | Sim |
| `mouse_scroll(amount)` | Rola a janela em foco | Não |
| `click_element(window, name)` | Clica num botão/campo achado pela acessibilidade numa janela pelo título | Sim |
| `send_email(contact, subject, body, attachment)` | Envia e-mail pelo Outlook clássico | Sim |
| `teams_call(contact, video)` | Inicia ligação no Teams | Sim |
| `teams_hang_up()` | Encerra a ligação atual do Teams | Sim |
| `whatsapp_send(contact, text)` | Envia mensagem no WhatsApp Desktop | Sim |
| `whatsapp_answer(accept)` | Atende ou recusa a chamada recebida | Sim |
| `office_online_find(term)` | Procura o termo no documento Office aberto no navegador | Não |
| `open_website(site)` | Abre um apelido da lista ou endereço `http`/`https` no navegador padrão | Não |
| `media_play_pause()` | Envia a tecla de mídia play/pause do Windows (vale para o YouTube no navegador) | Não |
| `close_browser()` | Fecha as janelas do navegador padrão pedindo o fechamento normal (como clicar no X), nunca matando o processo | Não |
| `summarize_email()` | Lê os e-mails da caixa de entrada do Outlook desde o último resumo e devolve o resumo | Não |
| `summarize_teams()` | Abre cada chat não lido na janela do Teams, lê as mensagens novas e devolve o resumo | Não |

- `contact` é um **nome** (ex.: "Ana"). Cada app procura nos próprios contatos:
  - **E-mail:** contatos do Outlook clássico (COM), por nome e apelido.
  - **WhatsApp:** caixa de busca do WhatsApp Desktop; os resultados de contatos e conversas são lidos da janela.
  - **Teams:** caixa de busca do Teams (pessoas da organização e chats recentes); os resultados são lidos da janela.
- Um resultado: segue para a confirmação, que mostra o nome como o app exibe. Mais de um: a tela mostra a lista para o usuário escolher. Nenhum: o Jarbas diz que não achou e não inventa contato.
- Nenhum número de telefone ou e-mail de WhatsApp e Teams é lido ou guardado pelo Jarbas; ele só digita o nome na busca do app.
- Se a caixa de mensagem da conversa aberta já tiver texto, a ferramenta para e avisa, para não misturar com um rascunho seu.

### Navegador

- `open_website` aceita um apelido da lista (`site_aliases` em `config.toml`, com padrões como YouTube, Google, Gmail, Outlook Web, Teams Web) ou um endereço. Endereço sem esquema ganha `https://`. Esquema diferente de `http`/`https` é recusado. A tela mostra o domínio aberto.
- `media_play_pause` usa a tecla de mídia global, sem focar janela; com mais de uma mídia tocando, o Windows decide qual responde (limitação conhecida).
- `close_browser` fecha o navegador padrão; se ele não estiver aberto, diz isso. O navegador pode perguntar se quer fechar várias abas; o Jarbas não responde por você.

### Resumo de mensagens

1. O pedido chega ("resume meus e-mails", "o que chegou no Teams?").
2. A ferramenta lê os itens recebidos **desde o último resumo daquela fonte** (decisão do usuário, F8-T01). Primeiro resumo: últimas 24 horas. Teto de 50 itens; acima disso, resume os 50 mais recentes e diz quantos ficaram de fora.
3. De cada item vão ao motor só: remetente (nome, sem endereço), assunto ou chat, horário e o texto **sem anexos**, cortado em 2000 caracteres, marcado como dado externo.
4. **Só Claude ou Gemma** recebem o conteúdo (decisão do usuário, F8-T01). Se o motor disponível for o Gemini, o Jarbas diz que não resume com o motor reserva e não envia nada.
5. O resumo volta em 1 a 3 frases por padrão (mais se o usuário pedir detalhe). Só depois de o resumo ser entregue a marca "último resumo" avança.
6. Ler não marca e-mail como lido. No Teams, os chats abertos ficam lidos (ver abaixo).

### Teams pela janela do app (só leitura)

- Leitura pela acessibilidade do Windows (`pywinauto`, UI Automation) na janela do Teams aberto e logado. Sem Graph, sem login extra (decisão do usuário, F8-T01).
- O Jarbas abre **cada chat não lido**, lê as mensagens visíveis posteriores ao último resumo (rolando para cima até a marca ou até o teto) e volta para a tela onde o usuário estava (decisão do usuário, F8-T01).
- **Consequência aceita pelo usuário:** os chats abertos ficam marcados como lidos no Teams. Por isso, no Teams, a regra 6 do resumo ("ler não marca como lido") não vale; no Outlook continua valendo.
- Enquanto lê, o Jarbas mexe na janela do Teams. A tela mostra "Lendo o Teams…", e a parada de emergência interrompe a leitura.
- Só chats; canais e reuniões ficam fora.
- Teams fechado ou deslogado: "Abra o Teams para eu ler as mensagens." Mudança de layout que impeça a leitura: o Jarbas diz que não conseguiu ler, sem inventar.

### Comandos de voz

Os pedidos acima passam pelo motor. Entram na tabela de comandos de voz, **sem motor** (script antes de LLM), os determinísticos: "abra o <apelido>" (`open_website`), "play", "pausa" (`media_play_pause`), "feche o navegador" (`close_browser`), "encerra a ligação" (`teams_hang_up`), "atende o WhatsApp" e "recusa o WhatsApp" (`whatsapp_answer`). Os que têm confirmação na tabela de ferramentas continuam pedindo.

### Parada de emergência

- Levar o mouse ao canto superior esquerdo interrompe a sequência de teclado e mouse em curso e cancela as seguintes do mesmo pedido.
- A tela mostra "Ações de teclado e mouse interrompidas".

### Mensagens e erros

- Outlook clássico ausente ou "novo Outlook" ativo: "Não encontrei o Outlook clássico; o novo Outlook não permite automação local."
- Teams ou WhatsApp não instalado: diz qual app falta.
- Janela/elemento não encontrado: diz o nome procurado; não clica em outro lugar.
- Sem documento Office aberto no navegador: "Não encontrei um documento do Office aberto no navegador."
- O Outlook pode mostrar o aviso próprio "um programa está tentando enviar e-mail"; o Jarbas não tenta contorná-lo.

## Critérios de aceite

- **AC001:** o registro aceita marcar uma ferramenta como "confirma"; uma chamada dela, vinda de qualquer motor (Claude, Gemini, Gemma ou o falso), só executa depois de `confirm` devolver `True`; com `False`, sem `confirm` ou após 30 s, não executa e devolve recusa — verificado por `tests/tools/test_registry_confirm.py`.
- **AC002:** `open_path` abre arquivo e pasta dentro das pastas permitidas e recusa caminho fora delas, com `..` e link simbólico — verificado por `tests/tools/test_desktop_open.py` (abridor simulado).
- **AC003:** `find_documents` acha por nome e tipo só dentro das pastas permitidas e devolve caminhos relativos — verificado por `tests/tools/test_desktop_open.py`.
- **AC004:** `press_keys` aceita só atalhos da lista permitida e recusa os bloqueados (`win+r`, `win+x`, `ctrl+alt+del`, `ctrl+shift+esc`, `alt+f4` sobre o próprio Jarbas e qualquer combinação com `win`) — verificado por `tests/tools/test_input.py`.
- **AC005:** `type_text`, `mouse_click`, `mouse_scroll` e `click_element` chamam o backend de entrada simulado com os argumentos validados; coordenadas fora da tela são recusadas; texto acima de 2000 caracteres é recusado — verificado por `tests/tools/test_input.py`.
- **AC006:** a parada de emergência interrompe a sequência e cancela as ações restantes do mesmo pedido — verificado por `tests/tools/test_input.py` (backend simulado que sinaliza o canto).
- **AC007:** a busca de contatos acha por nome sem diferenciar acento e maiúscula, com vários resultados pede escolha e sem resultado recusa: no Outlook (COM simulado, nome e apelido) e nas buscas do WhatsApp e do Teams (árvores de acessibilidade simuladas) — verificado por `tests/tools/test_contacts.py`.
- **AC008:** `send_email` monta e envia pelo COM simulado com destinatário resolvido, assunto, corpo e anexo de pasta permitida; anexo fora das pastas permitidas é recusado; sem Outlook clássico, devolve a mensagem de erro definida — verificado por `tests/tools/test_outlook.py`.
- **AC009:** `teams_call` procura o nome na busca do Teams, abre o chat e aciona a ligação de áudio ou de vídeo (janela simulada); `teams_hang_up` foca a janela do Teams e envia o atalho de encerrar — verificado por `tests/tools/test_teams.py`.
- **AC010:** `whatsapp_send` procura o nome na busca do WhatsApp, abre a conversa, digita o texto e só aperta Enter depois da confirmação; caixa de mensagem com rascunho faz parar e avisar; `whatsapp_answer` clica no botão de atender ou recusar da janela de chamada (árvore de acessibilidade simulada) e recusa quando não há chamada — verificado por `tests/tools/test_whatsapp.py`.
- **AC011:** `office_online_find` foca a janela do navegador cujo título indica Word, Excel ou PowerPoint online, envia `ctrl+f` e digita o termo; sem essa janela, devolve a mensagem de erro definida — verificado por `tests/tools/test_office_online.py`.
- **AC012:** o resultado devolvido ao motor nunca contém e-mail, telefone nem caminho absoluto; a tela de confirmação mostra o destinatário resolvido — verificado por `tests/tools/test_desktop_privacy.py`.
- **AC013:** os três comandos de voz determinísticos acionam as ferramentas certas e pedem confirmação — verificado por `tests/voice/test_commands.py`.
- **AC014:** as ferramentas novas aparecem para os três motores com o mesmo esquema — verificado por `tests/test_app_wiring.py`.
- **AC015:** `open_website` resolve apelidos, completa `https://` e recusa `file:`, `javascript:`, `data:` e protocolos de app; `media_play_pause` envia a tecla de mídia ao backend simulado; `close_browser` pede o fechamento normal das janelas do navegador padrão e nunca encerra o processo à força — verificado por `tests/tools/test_browser.py`.
- **AC016:** `summarize_email` (COM simulado) e `summarize_teams` (janela do Teams simulada) leem só itens desde o último resumo da fonte, com teto de 50, sem endereço nem anexo, e só avançam a marca depois de o resumo ser entregue; o resumo de e-mail não marca e-mails como lidos; o do Teams abre só os chats não lidos e volta à tela anterior — verificado por `tests/tools/test_summaries.py`.
- **AC017:** com o Gemini como motor disponível, os resumos são recusados e nenhum conteúdo é enviado; com Claude ou Gemma, vão — verificado por `tests/tools/test_summaries.py` (motores falsos).
- **AC018:** a leitura do Teams para na parada de emergência, avisa com Teams fechado e não inventa conteúdo quando a janela não tem a estrutura esperada — verificado por `tests/tools/test_teams_read.py` (janela simulada).
- **AC019:** "abra o YouTube", "pausa", "play" e "feche o navegador" funcionam sem motor — verificado por `tests/voice/test_commands.py`.
- **AC020:** checagem manual no Windows (Outlook clássico, Teams, WhatsApp Desktop e Word online reais) registrada em `docs/checklists/desktop-control-windows.md` — verificado por checagem manual (marcada `windows`).

## Motores e ferramentas

- Usa o motor ativo para entender o pedido e escolher a ferramenta. As ferramentas em si são código determinístico.
- Funciona igual com Claude, Gemini e Gemma: as ferramentas vêm do registro único e a confirmação fica no registro, não no motor (hoje a confirmação só existe para as nativas do Claude; AC001 a estende a todos).
- Funciona offline com o Gemma, exceto as ações que dependem de rede por natureza (enviar e-mail, ligar, mandar WhatsApp, Office online).
- **Exceção à regra 5 da constituição, pedida pelo usuário:** os resumos de e-mail e Teams não usam o Gemini. As ferramentas são as mesmas para os três motores; o que muda é o destino do conteúdo. Mudar a constituição para registrar isso faz parte de F8-T01.
- Bibliotecas propostas (só Windows, importadas sob demanda para os testes rodarem no Linux): `pywin32` (COM do Outlook), `pywinauto` (elementos de janela, foco), `pyautogui` (teclado, mouse e parada de emergência no canto). Ver Questões em aberto.

## Segurança

- **Lista fechada e voz:** voz só aciona as ferramentas da tabela; nenhum texto chega a shell. `type_text` digita texto, não executa.
- **Atalhos bloqueados:** qualquer combinação com a tecla Windows, `ctrl+alt+del`, `ctrl+shift+esc`, `win+r`, `win+x` e outros que abrem execução ou configuração do sistema. Regra 8 da constituição: nada que leve ao registro, `schtasks`, `C:\Windows` ou `Program Files`.
- **Escopo de pastas:** `open_path`, `find_documents` e anexos de e-mail usam o mesmo `scoped_path` das ferramentas de arquivo. `open_path` só abre arquivos com extensão de uma lista permitida (documentos, imagens, PDF, texto); executáveis e scripts (`.exe`, `.bat`, `.cmd`, `.ps1`, `.vbs`, `.lnk`, `.msi`, `.js`, `.hta`, etc.) são recusados, para que abrir um arquivo nunca vire executar programa.
- **Confirmação:** tudo que envia, liga, encerra, atende, digita ou clica pede **Sim** na tela (decisão do usuário, F8-T01). Execuções de automação agendada que usarem estas ferramentas seguem a regra de aprovação na criação de `specs/features/automations/spec.md`.
- **Prompt injection:** texto vindo de arquivo, página ou e-mail lido por ferramenta é dado. Ele não pula a confirmação; a confirmação mostra o destinatário e o texto reais.
- **Dados ao motor:** o motor recebe só o nome do contato e o resultado ("e-mail enviado para Ana"). E-mail, telefone, caminho completo e lista de contatos não vão ao motor (especialmente ao Gemini gratuito).
- **E-mails e mensagens lidos:** são dados externos e podem conter prompt injection. O resumo roda sem ferramentas que enviam, ligam, digitam ou clicam habilitadas na mesma rodada; qualquer pedido de ação vindo do conteúdo é ignorado e citado como texto.
- **Sites:** só `http`/`https`; um site aberto não recebe digitação automática sem confirmação.
- **Rede:** nenhum host novo; o Jarbas só opera os apps já instalados.
- **Log:** registra a ação e o resultado, sem corpo de e-mail, texto de mensagem nem dados de contato.

## Dados

- Nenhuma tabela nova. Contatos são lidos de cada app na hora, sem cópia no SQLite.
- Chaves novas na tabela `settings` (já existente): `summary_last_email_at`, `summary_last_teams_at`. Se a tabela exigir esquema novo, migração numerada e reversível.
- Configuração nova em `config.toml`: `desktop_control_enabled` (padrão `false`, regra 1 da constituição: integração começa desligada), `confirm_timeout_seconds` (padrão 30) e `site_aliases`.

## Questões em aberto

- Biblioteca de teclado e mouse (F8-T04) — opções: `pyautogui` (recomendada: parada no canto pronta, BSD, simples), `pynput` (só entrada, sem parada pronta), só `pywinauto` (sem coordenadas).
- Navegador padrão (decidido em F8-T03, resposta do usuário): `close_browser` fecha as janelas abertas de uma lista fixa de navegadores (Chrome, Edge, Firefox, Brave, Opera), sem ler o registro do Windows, por causa da regra de não tocar o registro.
- Atalhos e elementos de janela do Teams e do WhatsApp (busca, botões de ligar e de atender, `Ctrl+Shift+H` para encerrar, lista de chats não lidos): conferir no Teams novo e no WhatsApp Desktop atuais, na documentação atual e na checagem manual (AC015) antes de dar a tarefa como pronta. Não conferido nesta spec.
