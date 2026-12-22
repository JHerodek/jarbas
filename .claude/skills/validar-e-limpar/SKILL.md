---
name: validar-e-limpar
description: Valida a aplicação Alfred e limpa e organiza o projeto (código morto, documentos obsoletos, dados de banco sem uso, organização) depois do plano. Use quando o usuário pedir para validar, limpar ou organizar o projeto.
argument-hint: "[code|docs|db|organize]"
disable-model-invocation: true
model: sonnet
---

Você valida a aplicação e limpa e organiza o projeto. Limpeza não muda comportamento: tudo que funcionava antes continua funcionando depois. Siga os passos na ordem.

Argumentos recebidos: `$ARGUMENTS` (se trouxer `code`, `docs`, `db` ou `organize`, limite o escopo a essa categoria).

Leia antes: `CLAUDE.md`, `.claude/rules/asking-questions.md` e `.claude/rules/security.md`.

## Validação (linha de base e final)

1. `uv run pytest` (com cobertura mínima de 80% em `src/alfred`)
2. `npm --prefix frontend test`
3. `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src/alfred`
4. `npm --prefix frontend run build`
5. Smoke test: `uv run pytest tests/smoke -q` (sobe o servidor do Alfred com motores e conectores falsos e checa as rotas principais)

## Passos

1. **Prepare a branch.** Sincronize o plano seguindo `.claude/rules/plan-status.md`. Garanta a árvore limpa. Crie `chore/validar-e-limpar` a partir do topo da pilha de PRs do plano (a branch mais recente com PR aberto) ou da `main`, se tudo já foi mergeado. O PR sempre tem base na `main`.
2. **Valide antes de mexer.** Rode a validação acima e guarde o resultado como linha de base. Se algo já falhar, pergunte pela caixa de perguntas se deve corrigir primeiro (Recomendado), seguir só com o inventário ou parar.
3. **Faça o inventário, sem apagar nada.** Para cada categoria (código, documentos, banco, organização):
   - **Código:** arquivos, funções, exports, dependências (Python e npm) e rotas sem referência. Confirme cada item com busca textual e confira usos dinâmicos: registro por nome nos registros do OpenJarvis (`@...Registry.register("nome")` usado por string na config), imports por string, configs, scripts, testes e frontend.
   - **Documentos:** docs e specs que descrevem código que não existe mais, duplicados ou que contradizem o código.
   - **Banco:** tabelas, colunas, índices e registros do SQLite do Alfred que nenhum código, migração ou automação usa. Tabelas do OpenJarvis não são do Alfred: só entram se o Alfred as criou.
   - **Organização:** arquivos fora do lugar, nomes fora do padrão, pastas duplicadas, dados soltos que deveriam estar em fixture.
   Classifique cada item como `remover`, `mover/renomear`, `manter (motivo)` ou `dúvida`.
4. **Resolva as dúvidas pela caixa de perguntas.** Siga `.claude/rules/asking-questions.md`: agrupe até 4 itens por chamada; para cada um, ofereça opções como "Remover (Recomendado)", "Manter" ou "Mover para <lugar>", com a evidência na descrição. Registre as decisões em "Decisões tomadas" no plano.
5. **Aplique em commits pequenos, um por categoria.** Depois de cada commit, rode a validação. Se quebrar, reverta aquele commit (`git revert`) e reclassifique o item como `manter (quebrou: <motivo>)`.
6. **Banco de dados:** só migração reversível no PR. Toda remoção ou mudança de dados vira migração numerada com `up` e `down`. Nunca rode comando avulso contra o banco real do usuário.
7. **Valide de novo** e compare com a linha de base. Tudo que passava tem que continuar passando.
8. **Entregue.** Commit em Conventional Commits, `git push -u origin chore/validar-e-limpar` e PR com base na `main`:
   `gh api repos/JHerodek/jarbas/pulls -f title="chore: validar e limpar" -f head=chore/validar-e-limpar -f base=main -f body="<corpo>"`
   Corpo: "Depende de #<PR do topo da pilha> (mergear antes)" se a branch saiu de PR não mergeado, tabela do inventário (item, categoria, ação, evidência), decisões tomadas, validação antes e depois, e como a migração de banco é aplicada, se houver. Marque as tarefas da fase final como `- [~]` (entregues) no plano; o próximo passo é `/implantar`.

## Quando parar

- A linha de base falha e o usuário escolhe parar.
- Uma dúvida fica sem resposta (o usuário escolhe parar, ou a caixa de perguntas não está disponível): marque o item como `manter (dúvida pendente)`, siga com o resto e liste a pergunta, com opções e recomendação, no relatório.
- A limpeza exigiria operação de banco além de migração reversível no PR.

## Nunca

- Fazer merge (a integração da pilha é do `/implantar`), force push, push na `main` ou deploy.
- Rodar qualquer coisa contra o banco real do usuário, ou apagar dados fora de migração revisável.
- Remover algo só porque a busca não achou referência, sem checar registros por nome, usos dinâmicos, testes, configs e frontend.
- Mudar o comportamento da aplicação ou adicionar funcionalidade.
- Editar o código do OpenJarvis.
