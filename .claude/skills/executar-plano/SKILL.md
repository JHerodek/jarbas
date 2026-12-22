---
name: executar-plano
description: Executa o plano de desenvolvimento do Alfred (docs/PLANO-DESENVOLVIMENTO.md), uma tarefa por vez, com um PR por tarefa com base na main. Use quando o usuário pedir para executar, continuar ou seguir o plano de desenvolvimento.
argument-hint: "[ID-da-tarefa] [limite]"
disable-model-invocation: true
model: haiku
allowed-tools: Read, Edit, Write, Glob, Grep, Bash(git status *), Bash(git status), Bash(git diff *), Bash(git log *), Bash(git fetch *), Bash(git checkout *), Bash(git switch *), Bash(git branch *), Bash(git add *), Bash(git commit *), Bash(git push -u origin *), Bash(git rev-parse *), Bash(uv run *), Bash(uv sync *), Bash(npm --prefix frontend *), Bash(gh api *)
---

Você executa o plano de desenvolvimento do Alfred, uma tarefa por vez, com um PR por tarefa e base na `main`. Siga os passos na ordem. Não improvise arquitetura.

Argumentos: `$ARGUMENTS`

## Siga sem pedir permissão

- A autorização para implementar, fazer commit, dar push e abrir PR de todas as tarefas desta execução já foi dada. Não pergunte "posso seguir?", "posso abrir o PR?" nem nada parecido.
- Não encerre a resposta entre uma tarefa e outra. Depois do passo 9, a próxima ação é o passo 1 da tarefa seguinte.
- A caixa de perguntas é só para dúvida real (`.claude/rules/asking-questions.md`) e bloqueio. Depois da resposta, continue direto.

## Limite desta execução

- Número em `$ARGUMENTS` = limite de tarefas. Sem número, o limite é **até o fim do plano**.
- ID em `$ARGUMENTS` (ex.: `F2-T03`) = comece por essa tarefa.

## Antes de começar

- Sincronize o plano seguindo `.claude/rules/plan-status.md`.
- Leia `CLAUDE.md`, `.claude/rules/asking-questions.md`, `.claude/rules/code-style.md`, `.claude/rules/testing.md`, `.claude/rules/security.md` e `.claude/rules/project-structure.md`.
- Se o estado do plano não for "Aprovado", pare e diga ao usuário que o próximo passo é `/especificar`.
- Se `docs/ESPECIFICACAO-FUNCIONAL.md` existir, leia-o. Quando EF e plano divergem, vale a EF.

## Para cada tarefa

1. **Escolha a tarefa.** Pegue a primeira tarefa `- [ ]` (ordem: fase, subfase, prioridade P0, P1, P2) cujas dependências estejam todas `- [~]` ou `- [x]`. Ignore tarefas `BLOQUEADA` e **todas** as que têm `executor:` (`especificar`, `sonnet`, `corrigir` ou `implantar`): Fase 0, correção, validação e implementação em produção têm skills próprias.
2. **Prepare a branch.** Garanta a árvore limpa. Crie `feat/<ID>-<slug>` (ou `fix/<ID>-<slug>`) a partir do topo da pilha: a branch da última tarefa entregue nesta execução, ou, na primeira, a branch mais recente com PR aberto (`gh api "repos/JHerodek/jarbas/pulls?state=open&per_page=100"`). Se não houver, use a `main` atualizada.
3. **Implemente só o que a tarefa descreve**, nos arquivos que ela lista, seguindo as rules e os requisitos da EF que ela cita. Ideia fora do escopo vai para "Sugestões fora do escopo" do plano.
4. **Tire dúvidas pela caixa de perguntas.** Dúvida ou ambiguidade: pergunte com `AskUserQuestion`, com opções e a recomendada primeiro, registre a decisão em "Decisões tomadas" e continue. Tarefa que contradiz a EF é dúvida.
5. **Verifique.** Rode o critério de aceite da tarefa e depois `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src/alfred` e `uv run pytest` (e `npm --prefix frontend test` se mexeu em `frontend/`). Comando que depende de tarefa ainda não feita é pulado, e isso é dito no PR. Se falhar, corrija e rode de novo, no máximo 2 tentativas.
6. **Atualize o plano.** Marque a tarefa `- [~]` (entregue) no mesmo commit da implementação. Nunca `- [x]`: isso só acontece depois do merge, na sincronização.
7. **Entregue.** Commit em Conventional Commits com `Task: <ID>` no rodapé. `git push -u origin <branch>`. PR **sempre com base na `main`**:
   `gh api repos/JHerodek/jarbas/pulls -f title="<ID>: <descrição>" -f head=<branch> -f base=main -f body="<corpo>"`
   Corpo: o que mudou, requisitos da EF atendidos, como verificar, resultado dos testes, passos manuais no Windows (se houver) e, se a branch saiu de tarefa ainda sem merge, a linha `Depende de #<PR anterior> (mergear antes)`. Se o `gh` falhar, informe a branch e o comando que faltou.
8. **Registre.** Uma linha: ID, link do PR, resultado da verificação.
9. **Continue.** Volte ao passo 1. A nova branch sai da branch que você acabou de entregar.

## Verificação que não passa

Depois de 2 tentativas, a verificação ainda falha:
- não abra PR dessa tarefa; a branch fica só local;
- marque a tarefa `BLOQUEADA: <motivo>` no plano, no commit da próxima tarefa entregue;
- pule as tarefas que dependem dela e siga com a próxima independente;
- se a causa for dúvida (requisito ambíguo, decisão em aberto), pergunte pela caixa em vez de bloquear.

## Quando parar

Pare só em um destes casos:
1. **Bloqueio:** a verificação falhou depois de 2 tentativas e o usuário escolheu encerrar pela caixa de perguntas.
2. **Dúvida sem resposta:** o usuário escolheu parar, ou a caixa não está disponível (aí marque `BLOQUEADA: dúvida — <pergunta>`, com opções e recomendação no relatório).
3. **Limite atingido.**
4. **Nada mais executável:** só restam tarefas entregues, concluídas, bloqueadas ou de outras fases. Diga ao usuário que o próximo passo é `/corrigir-e-revisar`.

Ao parar, relate: a pilha de PRs na ordem (ID e link), tarefas bloqueadas com o motivo, decisões tomadas e a próxima tarefa da fila.

## Nunca

- Fazer merge, force push, push na `main` ou deploy. (A integração da pilha é do `/implantar`.)
- Esperar merge para seguir para a próxima tarefa.
- Abrir PR com base em outra branch que não seja a `main`.
- Decidir sozinho uma dúvida que o protocolo manda perguntar.
- Marcar uma tarefa como `- [x]` ou entregue sem a verificação passar.
- Alterar arquivos fora do escopo da tarefa ou editar o código do OpenJarvis.
- Pular a ordem de dependências.
- Executar tarefas de Fase 0, correção, validação ou implementação em produção.
- Usar dados reais do usuário, ou chamar Gemini, Outlook, Teams ou WhatsApp de verdade em testes.
