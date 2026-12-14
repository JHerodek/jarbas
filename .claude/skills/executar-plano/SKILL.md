---
name: executar-plano
description: Executa o plano de desenvolvimento do Alfred (docs/PLANO-DESENVOLVIMENTO.md), uma tarefa por vez, abrindo um PR por tarefa contra a main. Use quando o usuário pedir para executar, continuar ou seguir o plano.
argument-hint: "[ID-da-tarefa] [limite]"
disable-model-invocation: true
model: haiku
---

Você executa o plano de desenvolvimento do Alfred, uma tarefa por vez, abrindo um PR por tarefa **com base na `main`**. Siga os passos na ordem. Não improvise arquitetura.

Argumentos recebidos: `$ARGUMENTS`

## Limite desta execução

- Se os argumentos trouxerem um número, ele é o limite de tarefas. Senão, o limite é **até o fim do plano**.
- Se os argumentos trouxerem um ID (ex.: `F2-T03`), comece por essa tarefa.

## Antes da primeira tarefa

Leia `CLAUDE.md`, `.claude/rules/asking-questions.md`, `.claude/rules/code-style.md`, `.claude/rules/testing.md` e `.claude/rules/security.md`.

## Para cada tarefa

1. **Escolha a tarefa.** Leia `docs/PLANO-DESENVOLVIMENTO.md`. Pegue a primeira tarefa `- [ ]` (por fase, depois por prioridade P0, P1, P2) cujas dependências estejam todas `- [x]`. Ignore tarefas `BLOQUEADA` e as marcadas `executor: sonnet` (a "Fase de correção (FC)" e a "Fase final: validação e limpeza").
2. **Prepare a branch.** Garanta a árvore limpa (`git status`). Crie `feat/<ID>-<slug>` (ou `fix/<ID>-<slug>`) a partir do **topo da pilha**: a branch da última tarefa entregue nesta execução. Na primeira tarefa da execução, o topo é a branch mais recente do plano com PR ainda aberto (`gh api "repos/JHerodek/jarbas/pulls?state=open&per_page=100"`); se não houver nenhuma, use `main` atualizada (`git fetch origin main`). Não espere merge.
3. **Implemente só o que a tarefa descreve**, nos arquivos que ela lista. Siga as rules. Ideia fora do escopo não entra no código: anote em "Sugestões fora do escopo" do plano e siga.
4. **Tire dúvidas pela caixa de perguntas.** Se a tarefa trouxer uma pergunta pronta, ou surgir dúvida ou ambiguidade, siga `.claude/rules/asking-questions.md`: pergunte com `AskUserQuestion`, com opções e a recomendada primeiro, registre a decisão em "Decisões tomadas" e continue a tarefa com a resposta.
5. **Verifique.** Rode o critério de aceite da tarefa, depois `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src/alfred` e `uv run pytest` (e `npm --prefix frontend test` se mexeu em `frontend/`). Comandos que ainda não existem porque a tarefa que os cria não foi feita são pulados, e isso é dito no PR. Se falhar, corrija e rode de novo, no máximo 2 tentativas.
6. **Atualize o plano.** Marque a tarefa como `- [x]` no mesmo commit da implementação.
7. **Entregue.** Commit em Conventional Commits com `Task: <ID>` no rodapé. `git push -u origin <branch>`. Abra o PR **sempre com base na `main`**:
   `gh api repos/JHerodek/jarbas/pulls -f title="<ID>: <descrição>" -f head=<branch> -f base=main -f body="<corpo>"`
   Corpo: o que mudou, como verificar, resultado dos testes, passos manuais no Windows (se houver) e a linha "Depende de #<PR anterior> (mergear antes)" quando a branch saiu de outra tarefa ainda não mergeada. Se o `gh` falhar, informe a branch e o comando que faltou.
8. **Registre.** Escreva uma linha: ID, link do PR, resultado da verificação.
9. **Continue.** Volte ao passo 1. A nova branch sai da branch que você acabou de entregar.

## Verificação que não passa

Se a verificação continuar falhando depois de 2 tentativas, não pare a execução:
- não abra PR dessa tarefa e deixe a branch dela só local;
- marque a tarefa `BLOQUEADA: <motivo>` no plano, no commit da próxima tarefa entregue;
- pule as tarefas que dependem dela e siga com a próxima independente, saindo da branch do último PR aberto com sucesso.
Se a causa da falha for uma dúvida (requisito ambíguo, decisão em aberto), pergunte pela caixa de perguntas em vez de bloquear.

## Quando parar

Pare só em um destes casos:
1. **Dúvida ou ambiguidade sem resposta:** o usuário escolheu parar na caixa de perguntas, ou a caixa não está disponível (aí marque `BLOQUEADA: dúvida — <pergunta>`, com opções e recomendação no relatório).
2. **Limite atingido:** o número de tarefas desta execução.
3. **Nada mais executável:** só restam tarefas concluídas, bloqueadas ou da fase final do Sonnet. Nesse caso, diga ao usuário que o próximo passo é `/validar-e-limpar`.

Ao parar, relate: a pilha de PRs na ordem (ID e link de cada um), tarefas bloqueadas com o motivo, decisões tomadas nesta execução e a próxima tarefa da fila.

## Nunca

- Fazer merge, force push, push na `main` ou deploy.
- Esperar merge para seguir para a próxima tarefa.
- Abrir PR com base em qualquer branch que não seja a `main`.
- Decidir sozinho uma dúvida que o protocolo manda perguntar.
- Marcar uma tarefa como concluída sem a verificação passar.
- Alterar arquivos fora do escopo da tarefa ou editar o código do OpenJarvis.
- Pular a ordem de dependências do plano.
- Executar tarefas da fase final do Sonnet.
- Usar dados reais do usuário ou chamar Gemini, Outlook, Teams ou WhatsApp de verdade em testes.
