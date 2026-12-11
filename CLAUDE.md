# Jarbas

Assistente pessoal em pt-BR que recebe comandos por texto ou voz e executa automações recorrentes com o Claude, como relatórios enviados por e-mail. É um app desktop para Windows, com um rosto em esfera de energia como interface, e usa o Gemini (API gratuita) como motor reserva quando o Claude esgota ou quando o usuário escolhe, e uma IA local (Qwen3 4B pelo Foundry Local, da Microsoft) como último recurso offline. Projeto solo, repositório **público**: `JHerodek/jarbas`.

## Stack

- Python, com dependências e ambiente gerenciados pelo **uv** (`pyproject.toml` + `uv.lock`).
- Interface: **PySide6 / Qt** (QML para tela e animações; lógica em Python).
- Motor principal: **Claude Agent SDK** (Python). Motor reserva: **Gemini** via SDK `google-genai` (chave do Google AI Studio). Motor local: **Foundry Local** (modelo padrão `qwen3-4b`) pela API compatível com a OpenAI em `localhost`, via `httpx`.
- Persistência: SQLite local, com migrações numeradas e reversíveis.
- Testes: pytest + pytest-qt. Estilo: Ruff. Tipos: mypy. Empacotamento: PyInstaller.
- Sistema-alvo: **Windows** (macOS e Linux fora do escopo).

## Comandos

Todos **não verificados**: o código ainda não existe; a tarefa F1-T01 do plano cria o projeto.

| Ação | Comando |
|---|---|
| Instalar | `uv sync` |
| Rodar | `uv run jarbas` |
| Testar | `uv run pytest` |
| Lint | `uv run ruff check .` |
| Formatação | `uv run ruff format --check .` |
| Tipos | `uv run mypy src` |
| Build (Windows) | `uv run pyinstaller jarbas.spec --noconfirm` |

## Arquitetura (alvo do plano)

```
src/jarbas/
  app.py          # entrada: cria a janela Qt e o loop asyncio
  ui/             # janelas, QML, rosto em esfera de energia (qml/EnergyOrb.qml)
  engines/        # interface comum, ClaudeEngine, GeminiEngine, GemmaEngine, roteador com troca automática
  tools/          # registro único de ferramentas (lista fechada), usado pelos três motores
  voice/          # fala→texto (Whisper local), texto→fala, tabela de comandos de voz
  widgets/        # relógio, calculadora, pomodoro, editor Markdown, terminal
  automations/    # automações recorrentes e agendador interno
  observe/        # mapeamento de ações (coletores) e sugestões de automação
  storage/        # SQLite e migrações
  config.py       # configuração do usuário (motor ativo, pastas permitidas, dados)
specs/            # constitution, context, specs de features/widgets/apps (spec antes do código)
docs/PLANO-DESENVOLVIMENTO.md
```

## Regras invioláveis

- Toda dúvida sobre o projeto é feita pela caixa de perguntas (`AskUserQuestion`), com opções e uma recomendada; veja `.claude/rules/asking-questions.md`.
- **Local e offline primeiro:** o núcleo funciona sem API externa; integrações começam desligadas.
- **Script antes de LLM:** ação determinística é código; só vai ao motor o que exige raciocínio.
- **Voz nunca vira shell:** comando falado só aciona ações da lista fechada do registro de ferramentas. O terminal PowerShell (`shell_enabled`, desligado por padrão) só roda digitado e com confirmação.
- **Spec antes do código:** feature, widget ou app novo começa por `/nova-spec`.
- **Mesmas regras para todos os motores:** o Gemini e o Gemma têm os mesmos poderes e as mesmas restrições do Claude.
- Segredos (`GEMINI_API_KEY` e outros) ficam fora do repositório: em variável de ambiente ou digitados na tela de configurações e guardados no SQLite local (tabela `settings`, fora do repositório). Nunca em código versionado, log ou mensagem ao motor.
- Nunca toque o sistema do Windows (pasta do Windows, registro, `schtasks`): o hook bloqueia.
- Nunca altere o banco real do usuário por comando avulso: só migração reversível no PR.
- Testes nunca chamam APIs reais nem leem dados reais do usuário.
- Caminhos sensíveis: acesso **aberto** durante o desenvolvimento, por decisão do usuário; o bloqueio é a última tarefa do plano (FV-T07). Mesmo assim, nunca copie conteúdo de `.env` para código, log, commit ou PR.

Detalhes: `.claude/rules/code-style.md`, `.claude/rules/testing.md`, `.claude/rules/security.md`.

## Git

- Conventional Commits (`feat(voice): add whisper transcription`), com `Task: <ID>` no rodapé quando vier do plano.
- Branches: `feat/<ID>-<slug>`, `fix/<ID>-<slug>`, `chore/<slug>`.
- PRs abertos com `gh api repos/JHerodek/jarbas/pulls` (funciona local e na nuvem). Nunca merge, force push nem push na `main`.

## Plano de desenvolvimento

O plano está em `docs/PLANO-DESENVOLVIMENTO.md`. Para executar tarefas do plano, use `/executar-plano` (Haiku): ele cumpre uma tarefa por vez, empilha um PR por tarefa e segue para a próxima, parando só por dúvida ou ao atingir o limite do comando (sem número, o fim da fase atual). Ao final, use `/validar-e-limpar` (Sonnet) para validar a aplicação e limpar o que não é mais usado. Ao concluir qualquer tarefa do plano, marque-a `- [x]`.

Outras skills: `/review`, `/nova-spec`, `/fix-issue`, `/nova-automacao`.
