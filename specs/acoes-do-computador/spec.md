# Ações do computador: encerrar chamada do Teams, desligar, bloquear e abrir programas

- **Tarefa do plano:** FU-T20
- **Status:** rascunho

## Objetivo
O usuário pede ao Alfred, por texto ou por voz: "encerra a chamada do Teams", "desliga o computador", "bloqueia o computador" ou "abre o Bloco de Notas". O Alfred encerra a chamada no app do Teams do PC, desliga o Windows, bloqueia a tela ou abre um programa da lista que o usuário cadastrou.

## Fora do escopo
- Abrir programa que não está na lista, ou receber caminho, argumento ou comando falado.
- Reiniciar, hibernar, suspender ou fazer logoff.
- Encerrar a chamada no Teams Web (decisão: só o app do PC).
- Qualquer outro atalho do Teams (mutar, câmera, entrar em reunião).

## Fluxo
1. A voz vira texto e segue como mensagem comum de chat; só ferramentas da lista fechada podem ser acionadas (nada de shell).
2. Ferramentas novas na lista fechada:
   - `bloquear_computador` (tipo `local`, roda direto): `rundll32.exe user32.dll,LockWorkStation`.
   - `desligar_computador` (`externa`, confirmação): `shutdown /s /t 30`, com 30 segundos para desistir.
   - `cancelar_desligamento` (`local`): `shutdown /a`.
   - `encerrar_chamada_teams` (`externa`, confirmação): traz a janela do app do Teams para a frente e manda o atalho de desligar (Ctrl+Shift+H), com um script do PowerShell fixo no código, sem texto do usuário dentro.
   - `listar_programas` (`leitura`) e `abrir_programa` (`local`): `abrir_programa` recebe só o **nome** de um item da lista cadastrada.
3. Novo tipo de ferramenta, `local`: roda direto como a leitura, mas é uma ação (não só lê). O portão trata qualquer tipo que não seja `leitura` ou `local` como ação com confirmação.
4. Em Configurações, o usuário cadastra os programas permitidos (nome e caminho de um `.exe` ou `.lnk`); `GET` e `PUT /alfred/programas`.
5. A tela de Ferramentas ganha o grupo "Agem só no seu computador" (rodam direto, sem confirmação).

## Reuso do OpenJarvis
Nenhum. Usa o portão e o catálogo do Alfred.

## Dados
- Lista de programas permitidos na tabela `settings` (chave `programas`, JSON de `{nome, caminho}`); sem migração, é só uma chave nova.
- **Nada vai ao motor de IA** além do nome dos programas (em `listar_programas`) e do texto de resultado de cada ação. Caminhos completos não vão ao motor.

## Confirmações na tela
- `desligar_computador` e `encerrar_chamada_teams`: pedem confirmação no portão, com o texto exato do que vai acontecer.
- `bloquear_computador`, `cancelar_desligamento` e `abrir_programa`: sem confirmação (decisão do usuário para bloquear; abrir só vale para a lista do próprio usuário).

## Segurança
- **Voz nunca vira shell:** nenhum texto falado entra em comando. Os comandos são vetores de argumentos fixos (sem `shell=True`); `abrir_programa` só aceita um **nome** da lista e abre o caminho cadastrado.
- **Prompt injection:** um e-mail ou chat lido não pode abrir programa fora da lista, desligar ou encerrar chamada sem a confirmação do usuário. Bloquear sem confirmação foi escolha do usuário e só trava a tela (reversível pela senha).
- **Validação da lista:** nome de 1 a 40 caracteres, caminho absoluto do Windows terminando em `.exe` ou `.lnk`, no máximo 50 itens; sem argumentos no caminho.
- **Mesmas regras para todos os motores:** as ferramentas entram no mesmo catálogo e portão do Gemini e do Foundry.
- O script do Teams não interpola nada: é uma constante testada.

## Textos em pt-BR
Descrições das ferramentas e mensagens de resultado e erro em `src/alfred/tools/` (constantes); rótulos da tela em `frontend/src/i18n/pt-BR/` (`ferramentas.ts` e a seção de programas em `configuracoes-alfred.ts`).

## Critérios de aceite
- **CA-1:** cada comando usa exatamente os argumentos fixos esperados e nenhum texto do usuário (`uv run pytest tests/tools/test_sistema.py`).
- **CA-2:** `desligar_computador` e `encerrar_chamada_teams` ficam pendentes no portão e só rodam ao confirmar; `bloquear_computador`, `cancelar_desligamento` e `abrir_programa` rodam direto (`tests/tools/test_confirm.py` e `test_sistema.py`).
- **CA-3:** `abrir_programa` recusa nome fora da lista, ignora caminho ou argumento recebido do motor e abre o caminho cadastrado.
- **CA-4:** `PUT /alfred/programas` recusa caminho relativo, extensão que não seja `.exe` ou `.lnk`, nome vazio ou repetido e lista com mais de 50 itens; `GET` devolve o que foi salvo (`tests/test_rotas_programas.py`).
- **CA-5:** fora do Windows as ferramentas respondem "só funciona no Windows" e não executam nada.
- **CA-6:** a tela de Ferramentas mostra o grupo "Agem só no seu computador"; Configurações permite cadastrar e remover programas (`npm --prefix frontend test`).
- **CA-7 (manual, Windows):** com o Teams em chamada, "encerra a chamada" (após confirmar) desliga; "bloqueia o computador" bloqueia; "abre o Bloco de Notas" abre o programa cadastrado; "desliga o computador" (após confirmar) agenda o desligamento e "cancela o desligamento" o cancela.

## Riscos
- O atalho Ctrl+Shift+H e o título da janela do Teams podem mudar entre versões do app; o encerramento é por automação de janela e não foi verificado em Windows real.
- `SetForegroundWindow` pode ser barrado pelo Windows quando o Alfred não está em primeiro plano; o script usa `AppActivate` e, se não achar a janela, avisa que não encontrou o Teams.
- Desligar o PC pode perder trabalho não salvo: por isso a confirmação e os 30 segundos para cancelar.

## Ajustes pedidos pelo usuário depois da spec

- Bloquear, encerrar a chamada do Teams e abrir programas rodam **sem confirmação** (tipo `local`). Só desligar o Windows continua com confirmação.
- Abrir programa vale para **todos os programas instalados**: o Alfred lê os atalhos do Menu Iniciar (só leitura) e junta com a lista cadastrada em Configurações (cadastrado vence o de mesmo nome). A voz só passa o nome; caminho e parâmetros nunca vêm do pedido.
