# Aplicativo desktop do Alfred (Electron)

- **Tarefa do plano:** FU-T08 (spec) e FU-T09 (shell)
- **Status:** implementada (shell); o empacotamento no instalador é a FU-T10

## Objetivo
O Alfred abre como um aplicativo: janela própria sem barra de endereço, ícone na bandeja ao lado do relógio e início opcional com o Windows. Não é mais uma aba do navegador.

## Fora do escopo
- Auto-atualização; macOS e Linux; substituir o Tauri antigo do `frontend/src-tauri` (continua sem uso).

## Fluxo
1. O usuário abre `Alfred.exe` (atalho). Só uma instância roda; abrir de novo traz a janela para a frente.
2. Se `127.0.0.1:8765/health` não responde, o app sobe `.venv\Scripts\alfred.exe` escondido (com `ALFRED_SEM_NAVEGADOR=1`, log em `%APPDATA%\Alfred\logs\alfred.log`) e espera a porta (até 2 min).
3. A janela carrega `http://127.0.0.1:8765/`. Links externos abrem no navegador padrão; navegar para fora do servidor local dentro da janela é bloqueado.
4. O X esconde a janela na bandeja. Menu da bandeja: Abrir o Alfred, Ver o registro, Iniciar com o Windows, Sair.
5. "Sair" encerra o servidor e todos os filhos (`taskkill /T /F`). Se o servidor cair sozinho, aparece um aviso com o caminho do registro e o app fecha.
6. Na primeira execução instalada, liga o início com o Windows com `--minimizado` (sobe direto na bandeja). O usuário desliga pelo menu.

## Reuso do OpenJarvis
Nenhum.

## Dados
Nada novo. O servidor local não recebe tráfego de fora (`127.0.0.1`). Nada vai ao motor.

## Confirmações na tela
Nenhuma nova: o portão de confirmação continua no servidor.

## Textos em pt-BR
`desktop/textos.js` (menu da bandeja e erros).

## Critérios de aceite
- **CA-1:** `npm --prefix desktop test` (funções puras: origem local, links externos, permissões, caminhos, espera da porta).
- **CA-2:** `npm --prefix desktop run e2e`: a janela abre, `/health` responde, o X esconde sem derrubar o servidor, Sair fecha a porta.
- **CA-3:** microfone liberado só para a origem local; qualquer outra permissão negada.
- **CA-4:** manual no Windows: ícone na bandeja, início com o Windows e Sair sem processos órfãos (descrito no PR).

## Riscos
- Electron adiciona ~250 MB ao instalador.
- O ícone do `.exe` só é trocado no empacotamento (FU-T10, `rcedit`).
