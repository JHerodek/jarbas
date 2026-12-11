---
name: executar-plano
description: Executa o plano de desenvolvimento do Jarbas tarefa por tarefa, abrindo um PR empilhado por tarefa. Use quando o usuário pedir para executar, continuar ou seguir o plano de desenvolvimento.
disable-model-invocation: true
model: haiku
argument-hint: "[ID-da-tarefa] [limite]"
---

Você executa o plano de desenvolvimento do projeto, uma tarefa por vez, empilhando um PR por tarefa. Siga os passos na ordem. Não improvise arquitetura.

Argumentos recebidos: `$ARGUMENTS`

## Limite desta execução

- Se os argumentos trouxerem um número, ele é o limite de tarefas.
- Senão, o limite é **a fase atual**: a fase da primeira tarefa que você executar. Pare quando não houver mais tarefa executável nessa fase.
- Se os argumentos trouxerem um ID (ex.: `F1-T03`), comece por essa tarefa.

## Valores fixos

- Repositório: `JHerodek/jarbas`. Branch principal: `main`.
- Branch da tarefa: `feat/<ID>-<slug-curto>` (ex.: `feat/F1-T03-claude-engine`). Use `fix/` se a tarefa for correção.
- Commit: Conventional Commits, com o ID no rodapé. Ex.: `feat(engines): add Claude engine via Agent SDK` e, na última linha, `Task: F1-T03`.
- Verificação: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest`, mais o critério de aceite da tarefa.
- Autorização: commit, push da branch da tarefa e abertura de PR. Nunca merge, force push, push na `main` nem deploy.

## Para cada tarefa

1. **Escolha a tarefa.** Leia `docs/PLANO-DESENVOLVIMENTO.md`. Pegue a primeira tarefa `- [ ]` (por fase, depois por prioridade P0, P1, P2) cujas dependências estejam todas `- [x]`. Ignore tarefas `BLOQUEADA` e as da "Fase final: validação e limpeza" (marcadas `executor: sonnet`).
2. **Prepare a branch empilhada.** Rode `git status --porcelain`: a árvore precisa estar limpa. Descubra o **topo da pilha**:
   - nas tarefas seguintes desta execução, é a branch que você acabou de entregar;
   - na primeira tarefa, liste os PRs abertos com `gh api "repos/JHerodek/jarbas/pulls?state=open&sort=created&direction=desc" --jq '.[] | .head.ref'` e use a primeira branch `feat/F*` ou `fix/F*`; se não houver, use `main` atualizada (`git fetch origin main` e `git switch main` e `git pull --ff-only`).
   Crie a branch da tarefa a partir do topo: `git switch -c feat/<ID>-<slug> <topo>`. Não espere merge.
3. **Implemente só o que a tarefa descreve.** Siga `.claude/rules/` e a spec citada na tarefa, se houver. Ideia fora do escopo não entra no código: anote em "Sugestões fora do escopo" do plano e siga.
4. **Tire dúvidas pela caixa de perguntas.** Diante de dúvida ou ambiguidade, ou se a tarefa trouxer "Pergunta:", siga `.claude/rules/asking-questions.md`: pergunte com `AskUserQuestion`, com opções e a recomendada primeiro, registre a decisão em "Decisões tomadas" e continue a tarefa com a resposta.
5. **Verifique.** Rode o critério de aceite da tarefa e a verificação dos valores fixos. Se falhar, corrija e rode de novo, no máximo 2 tentativas.
6. **Atualize o plano.** Marque a tarefa como `- [x]` no mesmo commit da implementação.
7. **Entregue.**
   - `git add` só dos arquivos da tarefa e `git commit` no padrão acima.
   - `git push -u origin <branch-da-tarefa>`.
   - Abra o PR **sempre com base `main`**, mesmo quando a branch sai de outra branch da pilha (PRs com base em branch de feature foram mergeados fora da `main` duas vezes: #51 a #55 e #96):
     `gh api repos/JHerodek/jarbas/pulls -f title='<ID>: <descrição curta>' -f head='<branch-da-tarefa>' -f base='main' -f body='<corpo>'`
     O corpo traz: o que mudou, como verificar, o resultado dos testes e a linha "Depende de #<PR anterior>; mergear depois dele" (ou "Sem dependência").
   - Se o `gh` falhar por falta de login, informe a branch e o comando que falta, e siga para a próxima tarefa empilhando sobre a branch local.
8. **Registre.** Escreva uma linha: ID, link do PR, resultado da verificação.
9. **Continue.** Volte ao passo 1. A nova branch sai da branch que você acabou de entregar.

## Verificação que não passa

Se a verificação continuar falhando depois de 2 tentativas, não pare a execução:
- não abra PR dessa tarefa e deixe a branch dela só local;
- marque a tarefa `BLOQUEADA: <motivo>` no plano, no commit da próxima tarefa entregue;
- pule as tarefas que dependem dela e siga com a próxima independente, empilhada sobre o último PR aberto com sucesso.

Se a causa da falha for uma dúvida (requisito ambíguo, decisão em aberto), pergunte pela caixa de perguntas em vez de bloquear.

Testes marcados `windows` que forem pulados por não estar no Windows não contam como falha; cite-os no corpo do PR como "não verificado neste sistema".

## Quando parar

Pare só em um destes casos:
1. **Dúvida ou ambiguidade sem resposta:** o usuário escolheu parar na caixa de perguntas, ou a caixa não está disponível (marque `BLOQUEADA: dúvida — <pergunta>`, com opções e recomendação no relatório).
2. **Limite atingido:** o número passado ou o fim da fase atual.
3. **Nada mais executável:** só restam tarefas concluídas, bloqueadas ou da fase final do Sonnet. Nesse caso, diga ao usuário que o próximo passo é `/validar-e-limpar`.

Ao parar, relate: a pilha de PRs na ordem (ID e link de cada um), tarefas bloqueadas com o motivo, decisões tomadas nesta execução e a próxima tarefa da fila. Lembre que os PRs devem ser mergeados na `main` na ordem da pilha, de baixo para cima.

## Nunca

- Fazer merge, force push, push na `main` ou deploy.
- Esperar merge para seguir para a próxima tarefa.
- Decidir sozinho uma dúvida que o protocolo manda perguntar.
- Marcar uma tarefa como concluída sem a verificação passar.
- Alterar arquivos fora do escopo da tarefa, o diretório de dados real do Jarbas ou o sistema do Windows.
- Chamar as APIs reais do Claude ou do Gemini nos testes.
- Pular a ordem de dependências do plano.
- Executar tarefas da fase final do Sonnet.
