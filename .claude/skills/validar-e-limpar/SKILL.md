---
name: validar-e-limpar
description: Valida o Jarbas e limpa e organiza o projeto (código morto, documentos obsoletos, dados de banco sem uso, organização). Use quando o usuário pedir para validar a aplicação, limpar ou organizar o projeto depois do plano.
disable-model-invocation: true
model: sonnet
argument-hint: "[code|docs|db|organize]"
---

Você valida a aplicação e limpa e organiza o projeto. Limpeza não muda comportamento: tudo que funcionava antes continua funcionando depois. Siga os passos na ordem.

Argumentos recebidos: `$ARGUMENTS`. Se vier uma categoria (`code`, `docs`, `db`, `organize`), limite o escopo a ela.

## Valores fixos

- Repositório: `JHerodek/jarbas`. Branch principal: `main`.
- Categorias: código morto, documentos obsoletos, dados de banco sem uso, organização.
- Validação: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` e, no Windows, `uv run pyinstaller jarbas.spec --noconfirm`.
- Banco: só gerar migração reversível dentro do PR. Nunca aplicar no banco real do usuário.
- Autorização: commit, push da branch de limpeza e abertura de PR.

## Passos

1. **Prepare a branch.** Garanta a árvore limpa (`git status --porcelain`). Descubra o topo da pilha com `gh api "repos/JHerodek/jarbas/pulls?state=open&sort=created&direction=desc" --jq '.[] | .head.ref'` (primeira branch `feat/F*` ou `fix/F*`), ou use `main` atualizada se não houver PR aberto. Crie `chore/FV-cleanup` a partir dele.
2. **Valide antes de mexer.** Rode a validação e guarde o resultado como linha de base. Se algo já falhar, pergunte pela caixa de perguntas se deve corrigir primeiro (Recomendado), seguir só com o inventário ou parar.
3. **Faça o inventário, sem apagar nada.** Para cada categoria:
   - **Código:** módulos, funções, classes, dependências do `pyproject.toml`, ferramentas do registro e arquivos QML sem referência. Confirme cada item com busca textual e confira usos dinâmicos: imports por string, `importlib`, registro de ferramentas por nome, entry points do `pyproject.toml`, arquivos QML carregados por nome, `jarbas.spec` do PyInstaller, testes e CI.
   - **Documentos:** specs e docs que descrevem código que não existe mais, duplicados ou que contradizem o código.
   - **Banco:** tabelas, colunas e índices do SQLite que nenhum código, migração, automação ou coletor usa.
   - **Organização:** arquivos fora do lugar, nomes fora do padrão, pastas duplicadas, dados soltos que deveriam estar em `tests/fixtures/`.
   Classifique cada item como `remover`, `mover/renomear`, `manter (motivo)` ou `dúvida`.
4. **Resolva as dúvidas pela caixa de perguntas.** Siga `.claude/rules/asking-questions.md`: agrupe até 4 itens por chamada; para cada um, ofereça opções como "Remover (Recomendado)", "Manter" ou "Mover para <lugar>", com a evidência na descrição. Registre as decisões em "Decisões tomadas" no plano.
5. **Aplique em commits pequenos, um por categoria** (Conventional Commits, ex.: `chore(cleanup): remove unused tools`). Depois de cada commit, rode a validação. Se quebrar, reverta aquele commit com `git revert --no-edit HEAD` e reclassifique o item como `manter (quebrou: <motivo>)`.
6. **Banco de dados:** toda remoção ou mudança vira uma nova migração numerada com `up` e `down` dentro do PR, com teste que aplica e desfaz a migração num banco temporário. Nunca rode comando avulso e nunca toque no banco real do usuário.
7. **Valide de novo** e compare com a linha de base. Tudo que passava tem que continuar passando.
8. **Bloqueie os caminhos sensíveis (FV-T07).** Depois da validação final, faça a pergunta da tarefa FV-T07 pela caixa de perguntas, acrescente as regras `Read(...)` escolhidas em `permissions.deny` do `.claude/settings.json`, atualize a linha "Caminhos sensíveis" do `CLAUDE.md`, crie o teste do critério de aceite e rode a validação de novo. Commit próprio: `chore(security): deny access to sensitive paths`.
9. **Entregue.** Marque as tarefas da fase final como `- [x]` no plano. Faça o commit, `git push -u origin chore/FV-cleanup` e abra o PR:
   `gh api repos/JHerodek/jarbas/pulls -f title='FV: validação e limpeza' -f head='chore/FV-cleanup' -f base='<topo>' -f body='<corpo>'`
   O corpo traz: tabela do inventário (item, categoria, ação, evidência), decisões tomadas, validação antes e depois, e como aplicar a migração de banco, se houver.

## Quando parar

- A linha de base falha e o usuário escolhe parar.
- Uma dúvida fica sem resposta (o usuário escolhe parar, ou a caixa de perguntas não está disponível): marque o item como `manter (dúvida pendente)`, siga com o resto e liste a pergunta, com opções e recomendação, no relatório.
- A limpeza exigiria operação de banco além de gerar migração no PR.

## Nunca

- Fazer merge, force push, push na `main` ou deploy.
- Rodar qualquer coisa contra o banco real do usuário, ou apagar dados fora de migração revisável.
- Remover algo só porque a busca não achou referência, sem checar usos dinâmicos, testes, configs e CI.
- Mudar o comportamento da aplicação ou adicionar funcionalidade.
- Tocar o diretório de dados real do Jarbas ou o sistema do Windows.
