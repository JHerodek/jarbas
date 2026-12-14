---
name: review
description: Revisa as mudanças da branch atual do Alfred contra as rules do projeto, a spec e o critério de aceite da tarefa antes de abrir ou atualizar um PR. Use quando o usuário pedir revisão do código ou da branch.
argument-hint: "[ID-da-tarefa]"
---

Revise a branch atual. Tarefa (opcional): `$ARGUMENTS`.

1. Descubra a base: a branch anterior da pilha (PR aberto mais recente do plano) ou `main`. Rode `git diff <base>...HEAD --stat` e leia o diff.
2. Se houver ID, leia a tarefa em `docs/PLANO-DESENVOLVIMENTO.md` e a spec em `specs/` (se existir).
3. Delegue em paralelo, passando o diff e a tarefa:
   - `code-reviewer` (sempre);
   - `security-auditor`, se o diff tocar motores, ferramentas, navegador, conectores, WhatsApp, subprocessos ou segredos;
   - `privacy-auditor`, se o diff montar prompt com conteúdo de e-mail, Teams, WhatsApp ou documento;
   - `ptbr-reviewer`, se o diff tocar textos que o usuário vê (frontend, respostas, notificações).
4. Rode a verificação: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src/alfred`, `uv run pytest` e, se mexeu em `frontend/`, `npm --prefix frontend test`.
5. Entregue uma lista única, da mais grave para a menos grave: arquivo:linha, problema, correção sugerida. Separe "bloqueia o PR" de "sugestão". Diga se o critério de aceite foi cumprido.

Não corrija nada sem o usuário pedir. Dúvidas seguem `.claude/rules/asking-questions.md`.
