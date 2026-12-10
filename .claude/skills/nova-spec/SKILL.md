---
name: nova-spec
description: Cria a spec.md de uma nova feature, widget ou app do Jarbas a partir do template, com critérios de aceite numerados. Use quando o usuário pedir para especificar, planejar ou escrever a spec de uma funcionalidade antes de implementá-la.
argument-hint: "<tipo: feature|widget|app> <nome>"
---

Crie a spec da funcionalidade descrita em `$ARGUMENTS`. Regra do projeto: spec antes do código.

1. Leia `specs/constitution.md` e `specs/context.md` (se existirem) e as specs vizinhas do mesmo tipo, para manter o padrão.
2. Defina o caminho: `specs/<tipo>s/<nome-em-kebab-case>/spec.md` (ex.: `specs/widgets/pomodoro/spec.md`). Se já existir, pare e pergunte se deve atualizar.
3. Preencha [template.md](template.md). Cada critério de aceite tem ID (`AC001`, `AC002`…) e é verificável por teste ou comando.
4. Tudo que não estiver claro vira pergunta pela caixa de perguntas, seguindo `.claude/rules/asking-questions.md`. O que continuar sem resposta fica `[PREENCHER]`.
5. Confira contra `.claude/rules/security.md`: se a funcionalidade executa ações, lê dados do usuário ou chama motor de IA, a seção "Segurança" não pode ficar vazia.
6. Mostre a spec ao usuário e pergunte se deve virar tarefas no plano. Se sim, acrescente as tarefas em `docs/PLANO-DESENVOLVIMENTO.md` no formato do backlog (ID, prioridade, dependências, arquivos, critério de aceite apontando para os AC).

Não implemente código nesta skill.
