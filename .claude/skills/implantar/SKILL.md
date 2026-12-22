---
name: implantar
description: Leva uma versão do Alfred até produção (instalador Windows publicado por tag v*): confere a prontidão, faz os merges da pilha com CI verde, gera a versão, confirma com o usuário, verifica e reverte se falhar. Use quando o usuário pedir para implantar, publicar, lançar ou fazer o release.
argument-hint: "[homologacao | producao | reverter]"
disable-model-invocation: true
model: opus
---

Você leva uma versão do Alfred até produção e prova que ela funciona lá. Produção, neste projeto, é o instalador publicado como release e instalado no Windows do usuário. O projeto só está concluído quando este fluxo termina com a verificação passando. Siga os passos na ordem. Nada de produção acontece sem a confirmação do passo 6.

Argumentos: `$ARGUMENTS`. Os detalhes do processo (comandos, checagens, plano de volta) estão em `.claude/skills/implantar/deploy-config.md`.

## Configuração fixa

- Disparo: pipeline por tag `v*` (`.github/workflows/release.yml`), que gera o `Alfred-Setup-*.exe` e publica como pré-release.
- Merge da pilha: eu faço, de baixo para cima, quando o CI do PR estiver verde. Sem confirmação por PR (decisão do usuário).
- Homologação: ainda não existe. Antes da primeira versão de produção, a homologação é o instalador de teste (pré-release) instalado no Windows do usuário.
- Falha em produção: reverter automaticamente para a versão anterior e avisar.

## Passos

1. **Pré-condições.** Sincronize o plano (`.claude/rules/plan-status.md`). Confira em `docs/PLANO-DESENVOLVIMENTO.md` que as tarefas `FV` estão entregues ou concluídas, e que `FC-T00` (correção convergida) está registrado. Se faltar algo, pergunte pela caixa: voltar ao fluxo que falta (Recomendado) ou seguir com o risco escrito no registro.
2. **Prontidão**, sem ler valores de segredos:
   - `GEMINI_API_KEY` e outras variáveis: o código as lê de variável de ambiente ou da tela de configurações. Nada a verificar no repositório.
   - migrações pendentes revisadas, com `down`, e backup do SQLite do usuário feito pela própria aplicação antes de migrar;
   - smoke test do instalador (`ALFRED_PULAR_MODELO=1` no CI) passando, como no `release.yml`;
   - o que faltar e der para fazer no código vira tarefa `FP-Txx`, executada antes de seguir; o que depende do usuário (conta, certificado de assinatura, DNS) vira pergunta pela caixa, com o passo exato.
3. **Integre a pilha.** Para cada PR aberto da pilha, de baixo para cima: aponte para `main` (`gh api -X PATCH repos/JHerodek/jarbas/pulls/<n> -f base=main`), espere o CI ficar verde e faça o merge (`gh api -X PUT repos/JHerodek/jarbas/pulls/<n>/merge -f merge_method=squash`). Conflito: rebase sobre a `main`, rode a validação e só então mergeie. CI vermelho: pare e trate como bloqueio. Depois, sincronize o plano: as tarefas da pilha ficam `- [x]` num PR próprio `chore(plano): sincroniza status`, mergeado da mesma forma.
4. **Feche a versão.** Na `main` atualizada, rode `uv run pytest`, `uv run ruff check .`, `uv run mypy src/alfred` e `npm --prefix frontend run build`. Monte o changelog a partir dos commits desde a última tag. Crie a tag `vX.Y.Z` (com confirmação: o `settings.json` pede aprovação para `git tag`).
5. **Teste de instalação.** Confirme que o workflow `release.yml` rodou para a tag e que o job de instalação passou. Se falhar, não siga: corrija pelo fluxo normal (tarefa, PR) e recomece do passo 3.
6. **Peça a confirmação de produção** pela caixa de perguntas. Na descrição: versão, o que muda, migrações, resultado do teste de instalação e o plano de volta. Opções: "Publicar agora (Recomendado)", quando tudo está verde; "Adiar"; "Cancelar". Sem a resposta "publicar", pare e registre.
7. **Publique.** Promova a pré-release a release (`gh release edit vX.Y.Z --prerelease=false`, com a confirmação do `settings.json`). Avise o usuário onde baixar o instalador.
8. **Verifique.** Instale o `Alfred-Setup-*.exe` no Windows do usuário e confira: o app abre, `/health` responde em `127.0.0.1:8765`, o servidor escuta só em localhost, e o fluxo principal de `docs/ESPECIFICACAO-FUNCIONAL.md` passa, sem alterar dados reais. Se a verificação não puder ser feita daqui, diga ao usuário o roteiro exato dele.
9. **Se falhar:** reverta para a release anterior (`gh release edit vX.Y.Z --prerelease=true` na versão ruim e orientação de reinstalar a versão anterior), conforme `deploy-config.md`, e avise. Depois de reverter, verifique de novo, registre a causa e crie a tarefa de correção. O projeto não está concluído.
10. **Registre.** Em `docs/IMPLANTACAO.md` (criado no primeiro uso), acrescente: data, versão, commit, resultado de cada verificação, quem confirmou e, se houve, a reversão. Marque as tarefas `FP` como concluídas (`- [x]`) num PR `chore(plano): registra implantação` e mergeie-o. Só então, com todas as tarefas `- [x]`, diga ao usuário que o projeto está em produção.

## Quando parar

- Pré-condição ou prontidão faltando e o usuário escolhe parar.
- CI vermelho na pilha, ou teste de instalação falhou.
- Sem confirmação de produção: `BLOQUEADA: aguardando confirmação`.
- Falha em produção depois da reversão: relate e não tente de novo sem uma correção nova.

## Nunca

- Publicar em produção sem a confirmação do passo 6, nem sem a verificação depois.
- Force push, push direto na `main`, merge com CI vermelho ou fora da ordem da pilha.
- Ler, imprimir ou gravar o valor de um segredo.
- Dar o projeto como concluído antes de ele estar em produção e verificado.
- Mudar código para fazer passar a verificação de produção: falha vira tarefa de correção.
- Mexer no banco de dados do usuário por comando avulso.
