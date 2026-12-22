# Estados das tarefas e sincronização

Vale para as skills do plano, em `docs/PLANO-DESENVOLVIMENTO.md` e em `docs/PLANO-CORRECAO.md`.

## Estados (com git)

- `- [ ]` **pendente**.
- `- [~]` **entregue**: implementada, verificação passou e PR aberto. Formato: `- [~] F2-T03 … — entregue (PR #42)`. Quem marca é a skill que entregou, no commit da própria tarefa.
- `- [x]` **concluída**: o PR foi mergeado na `main`. Formato: `- [x] F2-T03 … — concluída (PR #42, merge em <data>)`. Quem marca é a sincronização.
- `BLOQUEADA: <motivo>`: tarefa parada; o motivo fica na linha.

Tarefa sem PR próprio é concluída quando as tarefas que a compõem estiverem concluídas.

## Base dos PRs

Todo PR tem base `main` (regra do `CLAUDE.md`). Tarefa que depende de outra ainda não mergeada sai da branch dela e o corpo do PR diz `Depende de #<n> (mergear antes)`.

## Merge

O Claude faz o merge de um PR quando: o CI está verde, o PR não tem conflito com a `main`, e o PR é o próximo da ordem de dependência. Nenhum merge com CI vermelho. Nenhum force push. Nenhum push direto na `main`. Merge de PR de tarefa de deploy (`/implantar`) segue a mesma regra.

## Sincronização (primeiro passo de toda skill do plano)

1. `git fetch origin main`.
2. Para cada tarefa `- [~]`, ache o PR pelo ID no nome da branch ou no título (`gh api "repos/JHerodek/jarbas/pulls?state=all&per_page=100"`).
3. Se o PR estiver `merged` na `main`, marque `- [x]` com o número do PR e a data do merge, no próximo commit do fluxo. Nunca commit direto na `main` só para isso.
4. PR fechado sem merge: volte a tarefa para `- [ ]` com a nota `PR #<n> fechado sem merge` e pergunte pela caixa de perguntas se deve ser refeita.
5. Diga no relatório quantas tarefas a sincronização concluiu.

## Sem git

Não há `- [~]` nem sincronização. Só `- [ ]`, `- [x]` (concluída quando a verificação passa) e `BLOQUEADA`.
