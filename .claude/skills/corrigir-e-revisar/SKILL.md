---
name: corrigir-e-revisar
description: Fase de correção do Alfred. Dois agentes autônomos (cacador-logica e cacador-fluxos) revisam o código em paralelo atrás de bugs e falhas de lógica; a sessão monta o plano de correção, executa e repete até os dois não acharem mais nada. Use quando o usuário pedir para caçar bugs, rodar a fase de correção ou revisar o código inteiro.
argument-hint: "[máx-rodadas]"
disable-model-invocation: true
model: sonnet
---

Você conduz a fase de correção (FC) do Alfred: revisar, planejar, corrigir e revisar de novo, até que dois caçadores independentes, rodando em paralelo, não achem mais nada. Siga os passos na ordem.

Argumentos recebidos: `$ARGUMENTS` (número = limite de rodadas; sem número, o limite é **5**; `pre` = modo pré-desenvolvimento, ver abaixo; `continuar` = retoma a rodada aberta em `docs/PLANO-CORRECAO.md`).

**Gravidade mínima:** crítica, alta e média entram no plano. Achado de baixa gravidade vai para "Informativos" e não impede o fim do ciclo.

## Modo `pre` (projeto existente, antes da Fase 1)

Corrige o código que já existe, para não construir em cima de bugs. Só roda com a EF aprovada (subfase `0-1` entregue). As rodadas são `P1`, `P2`…, as tarefas `FCP<n>-Txx`, na seção "Pré-desenvolvimento" de `docs/PLANO-CORRECAO.md`. O escopo é o código existente; o `cacador-logica` só cobra requisitos marcados `existente` na EF. Ao convergir, marque `FCP-T00` como entregue e diga que o próximo passo é `/executar-plano`.

Leia antes: `CLAUDE.md`, `.claude/rules/asking-questions.md`, `.claude/rules/code-style.md`, `.claude/rules/testing.md`, `.claude/rules/security.md` e `docs/PLANO-CORRECAO.md` (o registro da fase: rodadas, achados, descartados).

## Preparação (uma vez)

0. Sincronize o plano seguindo `.claude/rules/plan-status.md`.
1. Árvore limpa (`git status`). Crie `fix/FC-r1-<slug>` a partir do topo da pilha de PRs do plano (a branch mais recente com PR aberto: `gh api "repos/JHerodek/jarbas/pulls?state=open&per_page=100"`) ou da `main` atualizada, se tudo já foi mergeado. Rodadas seguintes saem da branch da rodada anterior; todo PR tem base na `main`.
2. Linha de base: `uv run pytest`, `npm --prefix frontend test`, ruff, mypy e `uv run pytest tests/smoke -q`. Se algo já falhar, anote em `docs/PLANO-CORRECAO.md` ("Linha de base") e trate como o primeiro item da rodada 1.

## Cada rodada N

### 1. Caçar (em paralelo, contexto limpo)

Dispare **na mesma mensagem** os dois agentes, com `Agent` (`subagent_type`: `cacador-logica` e `cacador-fluxos`), sem repassar nenhuma conclusão sua: eles precisam ser independentes. O prompt de cada um leva só:
- o hash do commit atual (`git rev-parse --short HEAD`);
- a rodada N e, se N > 1, a lista de arquivos que as correções da rodada anterior tocaram (para reler com atenção, **sem** limitar a busca a eles);
- as tabelas "Descartados" e "Corrigidos" de `docs/PLANO-CORRECAO.md`, para não reportarem de novo o que já foi decidido. Um item que reaparece com cenário **novo** é achado; o mesmo cenário não é.

Os agentes não têm `AskUserQuestion`: dúvidas voltam estruturadas na resposta deles. Espere os dois terminarem.

### 2. Triar

Você, e não os agentes, decide o que é real. Junte as duas respostas, una duplicatas (mesmo defeito, `L-` e `F-` diferentes) e, para cada achado:
- **Verifique no código** o cenário descrito; sempre que possível, escreva o teste que o reproduz e veja-o falhar. Achado que não se reproduz nem se confirma lendo o código vai para "Descartados" com o motivo.
- Classifique: `confirmado`, `descartado (motivo)` ou `dúvida`.
- Pendência que o plano já lista como "Pendente" não é bug: `descartado (pendência conhecida)`.
- Dúvidas (dos agentes ou suas) vão para a caixa de perguntas, conforme `.claude/rules/asking-questions.md`: pergunta com opções, recomendada primeiro. Registre a resposta em "Decisões tomadas" do plano principal.

### 3. Decidir se acabou

A rodada é **limpa** quando os dois agentes responderam `SEM ACHADOS`, ou quando tudo o que trouxeram foi descartado na triagem. Rodada limpa encerra a fase: vá ao passo "Encerramento".

Se N for igual ao limite e a rodada não estiver limpa, pare e use `AskUserQuestion`: "Continuar mais N rodadas (Recomendado)" / "Encerrar e entregar o que há". O limite existe para o laço não rodar sem fim, não para esconder achado.

### 4. Planejar

Acrescente a seção `## Rodada N` a `docs/PLANO-CORRECAO.md` com uma tarefa por defeito confirmado (ou grupo do mesmo defeito), no formato:

`- [ ] **FC-rN-TNN** <título> · <gravidade> · origem: L-x / F-y`
`  - Defeito: <cenário concreto>`
`  - Arquivos: <onde corrigir e onde testar>`
`  - Aceite: o teste novo `<caminho::nome>` falha antes e passa depois; verificação comum passa.`

Ordem: gravidade (crítica primeiro), depois dependência entre correções. Preencha também as tabelas "Achados" e "Descartados" da rodada.

### 5. Corrigir

Para cada tarefa, em ordem, acione o agente `bug-fixer` com a tarefa e a branch da rodada. Dúvida que ele devolver vai para a caixa de perguntas. Ele segue estes passos:
1. Escreva o teste que reproduz o defeito e veja-o falhar (sem dados reais nem serviços reais; `.claude/rules/testing.md`).
2. Corrija com a **menor mudança**. Sem refatoração nem funcionalidade nova. Não edite o OpenJarvis; estenda em `src/alfred/`. Se a correção exigir editar o OpenJarvis, mudar esquema fora de migração numerada e reversível, ou decidir algo em aberto, pergunte (caixa de perguntas) antes.
3. Rode o teste novo e depois `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src/alfred`, `uv run pytest` (e `npm --prefix frontend test` se mexeu em `frontend/`). Se falhar, corrija e rode de novo, no máximo 2 tentativas. Persistindo, reverta a tarefa (`git revert`), marque `BLOQUEADA: <motivo>` e siga; ela entra no relatório e a rodada seguinte a reavalia.
4. Marque `- [~]` (entregue) no plano de correção e faça commit `fix(<escopo>): <descrição>` com `Task: FC-rN-TNN` no rodapé. Um commit por tarefa.

### 6. Entregar a rodada e repetir

`git push -u origin <branch>` e PR com base na `main`:
`gh api repos/JHerodek/jarbas/pulls -f title="fix: correções da rodada N (FC)" -f head=<branch> -f base=main -f body="<corpo>"`
Corpo: "Depende de #<PR anterior> (mergear antes)" se a branch saiu de PR não mergeado, tabela de achados (ID, gravidade, ação), descartados com motivo, resultado da verificação e passos manuais no Windows, se houver.

Volte ao passo 1 com a próxima rodada, numa branch `fix/FC-r<N+1>-<slug>` saída desta. Os agentes da nova rodada são **novos** (contexto limpo), nunca a continuação dos anteriores.

## Encerramento

Quando uma rodada for limpa:
1. Registre-a em `docs/PLANO-CORRECAO.md` ("Rodada N: limpa, ambos sem achados") e marque a fase FC como entregue (`- [~]`) em `docs/PLANO-DESENVOLVIMENTO.md`.
2. Se esta rodada limpa não alterou nada além do registro, inclua o commit na branch da última rodada com PR; se não houve nenhuma correção em toda a fase, abra um PR só com o registro.
3. Relate: número de rodadas, achados por rodada e por agente, corrigidos, descartados (com motivo), tarefas `BLOQUEADA`, decisões tomadas e a pilha de PRs na ordem. Recomende `/validar-e-limpar` como próximo passo.

## Nunca

- Contar como "limpa" uma rodada em que um agente trouxe achado confirmado, ou em que só um dos dois rodou.
- Passar a um agente a sua conclusão ou o achado do outro agente (quebra a independência).
- Corrigir sem teste que reproduza o defeito, ou sem verificá-lo contra o código.
- Aceitar achado de estilo, refatoração ou hipótese sem cenário concreto.
- Fazer merge, force push, push na `main` ou abrir PR com base fora da `main`.
- Editar o código do OpenJarvis, rodar algo contra o banco real do usuário ou usar dados reais.
