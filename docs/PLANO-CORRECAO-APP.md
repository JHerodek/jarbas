# Plano de correção: o aplicativo precisa funcionar de verdade (fase FU)

Origem: relato do usuário em 14/12/2026, com três capturas de tela, depois de instalar o Alfred no Windows. O que foi relatado:

- abre uma aba do navegador e a tela diz "Não foi possível conectar ao backend do Alfred";
- não há onde colocar a chave do Gemini;
- existe uma aba de economia (comparativo de custo e energia) que o usuário pediu para retirar;
- o avatar é uma esfera, e o pedido era um rosto (mockup de referência);
- a voz não funciona ("Síntese de voz: Indisponível, sem voz pt-BR neste computador");
- o usuário quer **um aplicativo** (pode ser Electron), com ícone na bandeja e início com o Windows;
- "a aplicação simplesmente não funciona".

## Por que isso passou

336 testes de Python e 176 do front estavam verdes, mas **ninguém abriu o aplicativo real**: nenhum teste carrega a interface no navegador contra o servidor, e vários itens do plano ficaram `[x]` com "passo manual no Windows pendente". Por isso a primeira tarefa é um portão que abre a interface de verdade (FU-T01); sem ele, o resto repete o problema.

## Diagnóstico por sintoma

Verificado aqui (Linux) subindo `alfred` e abrindo a interface com o Chromium do Playwright. O que só roda no Windows está marcado como hipótese.

| Sintoma | O que está comprovado | Causa provável (hipótese quando indicado) |
|---|---|---|
| Não conecta | Com o servidor local e sem endereço salvo, a tela conecta ("LOCAL • ONLINE"). O endereço do servidor vem antes de tudo do `localStorage` (`frontend/src/lib/api.ts`, `getBase`), e o build é um PWA com service worker. | Hipótese: endereço antigo salvo no navegador, ou tela vinda do cache do PWA com o servidor parado. O atalho oculto engolia erros de subida (corrigido em parte na branch `claude/foundry-embutido`). |
| Sem lugar da chave | O campo "Chave do Gemini" existe em Configurações, mas essa tela falha com o servidor fora ("Não consegui carregar as configurações"). Sem chave, nada guia o usuário até ela. | Falta de primeira execução guiada e de aviso claro quando o servidor não responde. |
| Aba de economia | O painel "Sistema" (comparativo de custo, potência e energia) existe: `SystemPanel.tsx`, `EnergyDashboard.tsx`, `CostComparison.tsx`, aberto por botão no chat e por atalho. | Não achei no plano nenhuma tarefa que o retirasse; o pedido não foi registrado. |
| Avatar é uma esfera | `gerarMalhaCabeca` gera um elipsoide (12 anéis por 16 meridianos) sem traços e o componente o gira 360°. Nunca mostra rosto. | A F1-T08 foi aceita sem comparar com a referência. A imagem do mockup não está no repositório (`docs/design/LAYOUT.md` só a descreve). |
| Voz: fala | A tela mostra "sem voz pt-BR neste computador". O instalador só avisa. | O Windows do usuário não tem a voz Português (Brasil) instalada. |
| Voz: escuta | O download do modelo do faster-whisper falhou por TLS no PC do usuário. | Corrigido no PR #174 (modelo embutido no `.exe`), ainda sem `.exe` entregue e testado no Windows. |
| Janela do navegador | É o projeto atual: o servidor abre o navegador. | Decisão nova do usuário: aplicativo próprio. |
| Instalação | Erro 448 do Windows com a junção de pastas do Python do `uv`; Foundry Local não instalado; dependências baixadas na hora. | Em andamento na branch `claude/foundry-embutido` (build do instalador rodando). |

## Tarefas

Prioridade P0 = sem isso o aplicativo não presta. Cada tarefa termina com um comando que roda no contêiner Linux, ou com um passo manual descrito.

### Fase A: a interface funciona e está certa

- [x] **FU-T01** Portão de ponta a ponta da interface real · P0 · depende de: —
  - Teste que sobe o `alfred` numa porta livre, abre a interface compilada no Chromium (Playwright, já dependência do projeto) e confere: sem o banner de conexão, status "LOCAL • ONLINE", Configurações com o campo "Chave do Gemini", **sem** o painel de custo, avatar com pixels desenhados, cartão de voz com estado explicado. Roda no job Linux do CI, depois do build da interface.
  - Arquivos: `tests/e2e/test_interface_real.py`, `.github/workflows/ci.yml`.
  - Aceite: `uv run pytest tests/e2e -q --no-cov` passa; o teste falha se qualquer item acima voltar a regredir.
  - Feito: `tests/e2e/test_interface_real.py` sobe o servidor real (motor falso, dados temporários) e abre a interface compilada no Chromium: sem banner de conexão e sem "Comparativo de custo"; sem chave, o chat mostra o cartão e o botão leva às Configurações com o campo da chave; o avatar pinta o canvas. Roda no passo `tests/smoke tests/e2e` do job Linux do CI (depois do build do frontend); pula sozinho sem a interface compilada ou sem Chromium (`ALFRED_CHROMIUM` aponta outro Chromium). Fora da checagem: o cartão de voz, que depende do Windows.
- [x] **FU-T02** Conexão sempre com o servidor que serviu a tela · P0 · depende de: —
  - `getBase` passa a usar só o mesmo servidor (ignora `apiUrl` salvo e `VITE_API_URL`); remover "Alterar URL"; limpar o `apiUrl` antigo do `localStorage` ao abrir; remover o PWA e o service worker do build (a tela não pode abrir sem servidor). Quando o servidor não responde, mostrar "O Alfred não está rodando" com "Tentar de novo".
  - Arquivos: `frontend/src/lib/api.ts`, `frontend/vite.config.ts`, componente do banner, textos em pt-BR.
  - Aceite: `npm --prefix frontend test` com casos (apiUrl salvo ignorado; banner e botão) e FU-T01 passando.
- [x] **FU-T03** Primeira execução guiada: chave do Gemini · P0 · depende de: FU-T02
  - Sem chave e com o Gemini como motor, o chat mostra um cartão "Falta a chave do Gemini" com o botão "Colocar a chave", que abre Configurações no campo da chave, e a explicação de onde gerar a chave gratuita. A tela de Configurações carrega mesmo sem rede.
  - Arquivos: `frontend/src/components/Chat/*`, `frontend/src/components/configuracoes/*`, `src/alfred/configuracoes.py` se faltar rota.
  - Aceite: vitest do cartão e FU-T01 (fluxo sem chave).
- [x] **FU-T04** Remover o painel de economia (custo e energia) · P0 · depende de: —
  - Retirar `SystemPanel`, `EnergyDashboard`, `CostComparison`, o botão no chat, o atalho, o estado `systemPanelOpen`, as chamadas e os textos. A telemetria real (CPU, RAM, tokens por segundo) fica.
  - Aceite: `grep -rn "CostComparison\|EnergyDashboard\|SystemPanel" frontend/src` vazio; vitest e build passam; FU-T01 confere a ausência do texto "Comparativo de custo".
  - Feito (conferido na `main` em 15/12/2026): nenhuma referência a `SystemPanel`, `EnergyDashboard` ou `CostComparison` em `frontend/src`. Falta só o teste de ponta a ponta confirmar a ausência (FU-T01).
- [x] **FU-T05** Avatar com rosto, conforme a referência · P0 · depende de: imagem de referência no repositório (`docs/design/referencia-avatar.png`, enviada pelo usuário)
  - Malha de cabeça humana low-poly de frente: testa, sobrancelhas, olhos, nariz, lábios, maçãs do rosto, mandíbula, queixo e pescoço; vértices ciano com destaques âmbar e anéis de HUD ao redor. Em vez de girar 360°, um balanço leve de ±20°. A boca e o maxilar abrem com `mouthOpen`; os olhos piscam; os quatro estados continuam.
  - Arquivos: `frontend/src/avatar/malha.ts`, `projecao.ts`, `estados.ts`, `NeuralAvatar.tsx`, testes.
  - Aceite: vitest geométrico (dois olhos simétricos, nariz à frente do plano do rosto, região da boca abre); captura do Playwright com o avatar lado a lado com a referência para o usuário aprovar.
  - Feito por decisão do usuário em 15/12/2026: o rosto já está no código (`frontend/src/avatar/malha.ts`, com nariz e boca que abre) e o usuário dispensou a comparação lado a lado com a referência.
- [x] **FU-T06** Voz: fala · P0 · depende de: decisão abaixo
  - Hoje a fala depende da voz pt-BR do Windows (SAPI). Detectar a falta, explicar na tela e abrir `ms-settings:speech` com um botão. Alternativa maior (decisão pendente): voz neural offline embutida (Piper, pt-BR).
  - Aceite: teste da rota `/alfred/voz/disponivel` com e sem voz e mensagem na interface; passo manual no Windows.
- [x] **FU-T07** Voz: escuta · P0 · depende de: FU-T09
  - Modelo do faster-whisper já embutido (PR #174). Mostrar na tela o motivo quando a escuta não funciona (modelo ausente, microfone bloqueado), e o aplicativo conceder o microfone só à origem local.
  - Aceite: teste de `/alfred/voz/disponivel` e passo manual: falar e ver o texto no chat.

### Fase B: aplicativo Electron (substitui a bandeja em PowerShell da F7-T13)

- [x] **FU-T08** Spec do aplicativo desktop · P0 · depende de: —
  - `specs/app-desktop/spec.md` (via `/nova-spec`), substituindo `specs/bandeja`. Registrar no `CLAUDE.md` que o Electron substitui a interface no navegador e o Tauri.
- [x] **FU-T09** Shell Electron · P0 · depende de: FU-T08, FU-T02
  - Pasta `desktop/` com `main.js`: instância única; sobe o servidor `alfred.exe` escondido e espera a porta; janela própria (sem barra de endereço) carregando `http://127.0.0.1:8765/`; ícone na bandeja (Abrir, Ver o registro, Sair); o X esconde na bandeja; início com o Windows com `--minimizado` (sem janela); links externos abrem no navegador padrão; microfone permitido só para a origem local; Sair encerra o servidor e os filhos (`taskkill /T`); aviso com caminho do registro se o servidor cair.
  - Aceite: testes das funções puras (`node --test`); teste do Playwright `_electron` no CI Windows (abre a janela, `/health` responde, Sair fecha a porta).
- [x] **FU-T10** Instalador com o aplicativo · P0 · depende de: FU-T09, FU-T11
  - Electron em versão fixa, no pacote, renomeado `Alfred.exe` com o ícone do Alfred; atalhos do menu Iniciar e da área de trabalho apontam para ele; o início com o Windows vem do próprio Electron (o desinstalador remove a entrada). Retirar o atalho de Inicializar e a bandeja de `start.ps1` (que volta a ser um lançador simples para desenvolvimento).

### Fase C: instalação confiável

- [x] **FU-T11** Instalador offline sem erro 448 · P0 · depende de: —
  - Branch `claude/foundry-embutido`: Python real sem a junção do `uv`, pacotes e Chromium embutidos, modelo de voz embutido. Falta o build com o teste de instalação passar e o PR ser aberto.
  - Feito (conferido na `main` em 15/12/2026): instalador sem a junção do `uv`, com Python, pacotes (cache gravado pelo mesmo `uv.exe` do pacote), Chromium e voz embutidos; PRs #193 e #196. O teste de instalação e desinstalação silenciosas passa no CI (run `49443330247`).
- [x] **FU-T12** Foundry Local embutido · P0 · depende de: FU-T11
  - Instalar do pacote com `Add-AppxPackage` e conferir `foundry service status`. O modelo `qwen3-4b` continua baixado na instalação (escolha do usuário).
  - Feito (conferido na `main` em 15/12/2026): o pacote traz o Foundry Local (`winget download` no build) e o `install.ps1` o instala com `Add-AppxPackage`; o Alfred sobe o serviço sozinho (`foundry service start`, PR #191). Só testado no CI e com mocks: nada verificado com o Foundry real no Windows do usuário.
- [x] **FU-T13** Desinstalação completa · P1 · depende de: —
  - `scripts/desinstalar.ps1` e atalho "Desinstalar o Alfred": encerra o app, roda o desinstalador, apaga a pasta do programa, `%APPDATA%\Alfred` (com confirmação), a bridge do WhatsApp, o modelo de voz e os atalhos.
  - Feito no `installer/alfred.iss`: o desinstalador do Inno (encerra o app, remove programa, atalhos e início com o Windows, pergunta sobre os dados) ganhou o atalho "Desinstalar o Alfred" no Menu Iniciar. Não houve `scripts/desinstalar.ps1`: o desinstalador único evita dois caminhos. A desinstalação silenciosa já é testada no job do instalador.
- [x] **FU-T14** Validação no Windows · P0 · depende de: FU-T10, FU-T12
  - Job do CI no Windows: instala o `.exe` em silêncio, abre o aplicativo em modo de teste, confere `/health`, `/alfred/voz/disponivel`, o servidor sem rede e a desinstalação. Mais um roteiro manual curto no PR (janela, bandeja, reinício do Windows, voz).

### Fase D: fechamento

- [x] **FU-T15** Documentação e licenças · P1 · depende de: FU-T10
  - Atualizar `CLAUDE.md`, `README.md`, `docs/design/LAYOUT.md` e `NOTICE` (Electron e Chromium, Foundry Local de licença proprietária da Microsoft).
- [ ] **FU-T16** Fase de correção dos caçadores · P1 · depende de: todas
  - `/corrigir-e-revisar` até os dois caçadores não acharem mais nada.
  - Rodada 1 (15/12/2026, sem a skill: `security-auditor` + 2 `code-reviewer`): ~30 achados, conferidos no código antes de corrigir. PR 1 (rotas): origem nas rotas de configuração, Host local (anti DNS rebinding), chave fora do `repr`, callback OAuth que não gasta a tentativa com `state` errado. Faltam: login ChatGPT robusto, bloqueios do event loop, agendador/resumos, interface; decisões do usuário (confirmação do Teams, expiração de ações, abrir terminal).

## Ordem sugerida

1. Em paralelo: FU-T01, FU-T02, FU-T04 e FU-T11.
2. FU-T03, FU-T08 e FU-T05 (esta, quando a referência estiver no repositório).
3. FU-T09, FU-T07, FU-T06.
4. FU-T12, FU-T10, FU-T13, FU-T14.
5. FU-T15 e FU-T16.

## Decisões pendentes

| Pergunta | Recomendada |
|---|---|
| Onde está a imagem de referência do avatar? O repositório só tem a descrição. | O usuário envia a imagem; entra em `docs/design/referencia-avatar.png`. |
| Como resolver a fala sem voz pt-BR? | Primeiro detectar e guiar a instalar a voz do Windows (sem dependência nova); voz neural offline (Piper) só se o usuário quiser. |

## Riscos

- O Foundry Local é de licença proprietária da Microsoft; redistribuí-lo no `.exe` público pode ter restrição.
- O instalador com Python, pacotes, Chromium, Electron e modelo de voz deve passar de 1 GB; o limite de 2 GiB de arquivo de release do GitHub não pode ser ultrapassado.
- O que só roda no Windows (bandeja, microfone, Foundry, SAPI) só é provado no job do CI no Windows e no roteiro manual, nunca no contêiner Linux.

## Critério de pronto da fase

O usuário instala o `.exe`, abre o Alfred numa **janela própria**, vê o ícone na bandeja, reinicia o Windows e o Alfred volta sozinho. A tela conecta, a chave do Gemini é pedida e guardada, não há painel de economia, o avatar tem rosto e mexe a boca, e a voz fala e escuta em pt-BR.

- [ ] **FU-T17** Integração com o ChatGPT · P1 · depende de: FU-T03
  - Pedido do usuário: entrar com a conta do ChatGPT. Pendente: confirmar nas fontes oficiais da OpenAI se existe login de terceiros com a assinatura; se não existir, oferecer o motor "OpenAI" por chave de API (mesma lista de ferramentas e portão de confirmação, chave guardada como a do Gemini). Exige spec (`/nova-spec`) antes do código.
  - Pesquisa em 15/12/2026: a API tem cobrança separada da assinatura; **existe fluxo oficial** "Sign in with ChatGPT" com uso do plano para apps de código aberto locais (em preview; `developers.openai.com/siwc/token-sharing-open-source`). Spec em `specs/motor-openai/spec.md` (aprovada em 15/12/2026). **Feito:** login com a conta do ChatGPT (OAuth com PKCE, renovação, motor na API Responses, tela em Configurações). **Feito também:** modo chave de API (`OPENAI_API_KEY` ou chave digitada na tela, motor `openai`, mesmo cliente da API Responses). **Falta:** a prova com conta e chave reais (nada foi testado contra a OpenAI; só servidores falsos).
- [x] **FU-T18** Telas de Ferramentas e Agentes · P0 · depende de: — · spec: `specs/telas-ferramentas-agentes/spec.md`
  - Feito: `GET /alfred/ferramentas` (lista fechada, tipo, confirmação, integração e estado); tela de Ferramentas agrupada em "só leem" e "agem fora"; Agentes passa a mostrar só as automações do Alfred. Critério: `uv run pytest tests/tools/test_rotas_ferramentas.py` e `npm --prefix frontend test`.
- [x] **FU-T20** Ações do computador por voz e texto · P0 · depende de: FU-T18 · spec: `specs/acoes-do-computador/spec.md`
  - Feito: bloquear e encerrar chamada do Teams (sem confirmação), desligar o Windows (com confirmação), cancelar desligamento; abrir programa por nome entre os instalados (Menu Iniciar) e os cadastrados. Só testado com executores falsos: nada verificado em Windows real.
