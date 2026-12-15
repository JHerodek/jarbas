# Alfred

Assistente pessoal em português (pt-BR) para Windows. Resume e-mails, chats do Teams e mensagens do WhatsApp, cuida da agenda e automatiza tarefas com documentos da pasta do OneDrive.

O Alfred é construído sobre o [OpenJarvis](https://github.com/open-jarvis/OpenJarvis) (Apache 2.0), usado como dependência fixada em commit. Veja `NOTICE`.

## Status

Em desenvolvimento. O app é uma janela própria (Electron, em `desktop/`) com bandeja e início com o Windows; ela carrega a interface servida pelo comando `alfred`, que sobe o servidor em `127.0.0.1` com o roteador de motores (Gemini online, Foundry Local offline), as telas de Ferramentas e Agentes e a de configurações (inclui programas extras para abrir por voz). Várias funcionalidades já têm backend e testes, mas ainda não estão ligadas ao app (resumos, automações, voz, telemetria); o andamento está em `docs/PLANO-DESENVOLVIMENTO.md`.

## Desenvolvimento

Requisitos: Python 3.11 a 3.13 e [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run alfred
uv run pytest
uv run ruff check .
uv run mypy src/alfred
```

## Licença

Apache 2.0. Veja `LICENSE` e `NOTICE`.

## Requisitos no Windows

- **Node.js (LTS)**: necessário para compilar a interface e para o canal do WhatsApp (bridge Baileys). Instale sem permissão de administrador com `winget install OpenJS.NodeJS.LTS`. O aviso de risco de banimento aparece na tela de pareamento.
- **uv**: gerenciador do Python, veja [docs.astral.sh/uv](https://docs.astral.sh/uv/).
- **Foundry Local** (opcional, para o modo offline): `winget install Microsoft.FoundryLocal`. Sem ele, o Alfred funciona só online.

## Instalação e uso no Windows

Os scripts ficam em `scripts/` e não exigem permissão de administrador. Num terminal, na pasta do projeto:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

- `install.ps1` confere uv, Node.js e Foundry Local, instala as dependências do Python, baixa o Chromium do Playwright, compila a interface e a bridge do WhatsApp, baixa o modelo `base` da escuta e o `qwen3-4b` (se o Foundry existir), confere a voz pt-BR do Windows e cria os atalhos "Alfred" no menu Iniciar e na área de trabalho. Pode ser rodado de novo sem problemas.
- `start.ps1` sobe o Alfred em `127.0.0.1` e abre o navegador. Antes, configure a chave do Gemini (variável `GEMINI_API_KEY` ou a tela de configurações).

Se a política do computador bloquear os scripts, rode os comandos `uv` e `npm` que eles chamam, na ordem do `install.ps1`.

### Instalador `.exe`

Para quem não quer usar o terminal, há um instalador `Alfred-Setup-<versão>.exe` nas releases do GitHub. Ele instala por usuário, sem administrador, e já traz o `uv` e o Node.js portátil. Ao final, roda o mesmo passo do `install.ps1` e cria os atalhos "Alfred" (menu Iniciar e área de trabalho). A instalação precisa de internet para as dependências do Python e o Chromium.

- **Aviso do SmartScreen:** o instalador não é assinado. O Windows vai mostrar "O Windows protegeu o seu computador". Clique em "Mais informações" e depois em "Executar assim mesmo". Confira que o arquivo veio da página de releases deste repositório.
- **Pré-releases:** enquanto o instalador não for validado em um computador real, as releases saem marcadas como pré-release.
- **Desinstalação:** pelo "Aplicativos" do Windows. O programa é removido; antes de apagar `%APPDATA%\Alfred` (banco, perfil do navegador e sessão do WhatsApp), o desinstalador pergunta.
- **Componentes de terceiros:** as licenças do uv e do Node.js ficam em `licencas\` dentro da pasta instalada. Veja `NOTICE`.
