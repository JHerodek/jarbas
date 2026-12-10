---
name: review
description: Revisa as mudanças da branch atual contra as rules do projeto e a spec da tarefa antes de abrir ou atualizar um PR. Use quando o usuário pedir revisão do código ou da branch.
argument-hint: "[branch-base]"
---

Revise as mudanças da branch atual. Base: `$ARGUMENTS` se informada; senão, a branch de onde a atual saiu (o topo da pilha) ou `main`.

1. Liste as mudanças com `git diff --stat <base>...HEAD` e leia o diff completo.
2. Identifique a tarefa pelo ID no nome da branch e leia a tarefa em `docs/PLANO-DESENVOLVIMENTO.md` e a spec citada nela, se houver.
3. Delegue ao agente `code-reviewer` a revisão de correção e aderência às rules, passando o diff, a tarefa e a spec.
4. Se o diff tocar motores (`src/jarbas/engines/`), ferramentas, voz, mapeamento de ações, arquivos, subprocessos ou segredos, delegue também ao agente `security-auditor`.
5. Rode `uv run ruff check .`, `uv run mypy src` e `uv run pytest` e inclua o resultado.
6. Responda com: veredito (aprovar / pedir mudanças), achados ordenados por gravidade com `arquivo:linha`, critérios de aceite cumpridos e não cumpridos, e resultado dos comandos.

Não edite arquivos. Dúvidas seguem `.claude/rules/asking-questions.md`.
