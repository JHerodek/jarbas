# Padrão de pastas do código

Padrão escolhido na entrevista: **manter a estrutura atual**, organizada por funcionalidade. Mudar pasta agora quebra o que funciona, então este arquivo descreve o que existe e onde cada tipo de arquivo deve ficar.

## Árvore

```
src/alfred/          código Python do Alfred, uma pasta por funcionalidade
  engines/           motores (Gemini, Foundry Local, roteador online/offline, fila)
  browser/           perfil Playwright e login assistido
  channels/          WhatsApp (Baileys)
  connectors/        Outlook, Teams, OneDrive, WhatsApp (leitura)
  tools/             ferramentas do Alfred (lista fechada) e portão de confirmação
  text/              limpeza de texto e VTT
  voice/             fala e escuta
  automations/       resumos e automações agendadas
  storage/           SQLite e migrações numeradas
tests/               espelha src/alfred/ (tests/<funcionalidade>/test_<modulo>.py)
frontend/            interface React + Vite (cópia rebatizada do OpenJarvis, ver NOTICE)
desktop/             aplicativo Electron
installer/           instalador Windows (Inno Setup)
scripts/             install.ps1 e start.ps1
specs/               especificação por funcionalidade (TEMPLATE.md)
docs/                planos, EF, design
.claude/             configuração do Claude Code (rules, skills, agents, hooks)
```

## Regras de lugar

- Código novo de uma funcionalidade fica na pasta dela em `src/alfred/`. Código compartilhado sem dono fica em `src/alfred/` na raiz do pacote.
- Teste novo fica em `tests/<mesma-pasta>/`, com o mesmo nome do módulo, com prefixo `test_`.
- Migração de banco fica em `src/alfred/storage/` com número sequencial e par `up`/`down`.
- Código copiado do OpenJarvis mantém o cabeçalho de licença e entra em `NOTICE`.
- Nada de código novo em `frontend/src-tauri/`: o Tauri não é usado (o aplicativo é o `desktop/`).

## Adequação pendente

Nenhuma. A estrutura foi mantida por escolha (Rodada 6.3).
