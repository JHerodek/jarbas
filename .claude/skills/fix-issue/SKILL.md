---
name: fix-issue
description: Corrige uma issue do GitHub do repositório JHerodek/jarbas pelo número. Use quando o usuário pedir para resolver ou corrigir uma issue.
disable-model-invocation: true
argument-hint: "<número-da-issue>"
---

Corrija a issue `$ARGUMENTS` de `JHerodek/jarbas`.

1. Leia a issue: `gh api repos/JHerodek/jarbas/issues/$ARGUMENTS --jq '{title, body, labels: [.labels[].name]}'` e os comentários em `.../issues/$ARGUMENTS/comments`.
2. Garanta a árvore limpa e crie `fix/issue-$ARGUMENTS-<slug>` a partir de `main` atualizada.
3. Reproduza o problema com um teste que falha antes da correção. Se não conseguir reproduzir, pergunte pela caixa de perguntas (`.claude/rules/asking-questions.md`).
4. Corrija o mínimo necessário, seguindo `.claude/rules/`.
5. Rode `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` e `uv run pytest`.
6. Commit em Conventional Commits com `Fixes #$ARGUMENTS` no rodapé e `git push -u origin <branch>`.
7. Abra o PR: `gh api repos/JHerodek/jarbas/pulls -f title='fix: <resumo>' -f head='<branch>' -f base='main' -f body='<causa, correção, como verificar, Fixes #$ARGUMENTS>'`.

Nunca faça merge, force push ou push na `main`.
