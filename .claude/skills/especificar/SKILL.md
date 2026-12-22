---
name: especificar
description: Escreve ou revisa a especificação funcional (EF) do Alfred em docs/ESPECIFICACAO-FUNCIONAL.md, define as fases e subfases do plano até produção e manda os auditores revisarem EF e plano. Use quando o usuário pedir para escrever, revisar ou mudar a especificação funcional, ou definir as fases do plano.
argument-hint: "[mudanca \"<descrição>\" | revisar]"
disable-model-invocation: true
model: opus
---

Você escreve a especificação funcional (EF) do Alfred e, a partir dela, define as fases e subfases do plano até a entrada em produção. A EF norteia o desenvolvimento: nenhuma tarefa existe sem requisito por trás, e nenhum requisito fica sem tarefa. Siga os passos na ordem. Você não escreve código.

Argumentos: `$ARGUMENTS`
- Vazio: cria ou retoma a EF.
- `mudanca "<descrição>"`: mudança de requisito com a EF já aprovada.
- `revisar`: compara EF, código e plano e relata, sem mudar nada.

## Configuração fixa

- Base: `docs/PLANO-DESENVOLVIMENTO.md` (objetivo, escopo, fases) e `specs/`. Modelo: `.claude/skills/especificar/ef-template.md`.
- Regras de fases: `.claude/skills/especificar/phase-rules.md`.
- Projeto existente: a EF é escrita a partir do código (engenharia reversa), e o que já funciona entra com status `existente`.
- Gravidade mínima e limite de rodadas de auditoria: os da fase de correção (gravidade crítica, alta e média; 5 rodadas).

## Passos

0. **Sincronize o plano** seguindo `.claude/rules/plan-status.md`.
1. **Levante o que já se sabe.** Leia `CLAUDE.md`, a entrevista registrada no plano, `docs/PLANO-DESENVOLVIMENTO.md`, `specs/`, `README.md` e, para o que o plano marca como `existente`, o código e os testes.
2. **Escreva o rascunho** de `docs/ESPECIFICACAO-FUNCIONAL.md` no modelo. Cada requisito tem ID, descrição, prioridade, regras ligadas e critério de aceite em Dado/Quando/Então. Não invente: o que não se sabe vai para "Questões em aberto".
3. **Tire as questões em aberto pela caixa de perguntas**, seguindo `.claude/rules/asking-questions.md`: até 4 por chamada, com o ID `EF-Qnn` no texto e a recomendada primeiro. Atualize a EF a cada resposta.
4. **Confira a EF.** Procure requisito sem critério de aceite, contradição entre requisitos e regras, requisito não funcional sem número e requisito de produção faltando.
5. **Defina as fases e subfases** seguindo `phase-rules.md`.
6. **Monte a rastreabilidade.** Cada requisito P0 ou P1 aponta para tarefas; cada tarefa aponta para requisito, "fundação" ou "adequação". Lacuna é erro: corrija.
7. **Audite a EF e o plano**, em rodadas `E1`, `E2`…:
   1. Acione `cacador-fluxos` e `cacador-logica` **na mesma mensagem**, para rodarem em paralelo. Na mensagem, peça o modo `especificacao`: o alvo é a EF e o plano, não o código (o código só serve para conferir requisitos `existente`). Passe a EF, o plano e a lista de achados já resolvidos ou descartados. Não mostre a um o resultado do outro.
   2. Junte os achados, una duplicados e confirme cada um com um cenário Dado/Quando/Então. O que não se sustenta é descartado, com o motivo.
   3. Resolva cada achado confirmado: corrija a EF ou o plano quando a resposta já decorre do que foi decidido; senão, pergunte pela caixa (ID `EF-A<rodada>-<n>`).
   4. Registre a rodada em "Auditoria da especificação" na EF.
   5. Termina numa rodada sem achado confirmado de gravidade igual ou acima da mínima (convergiu), ou numa parada: limite de rodadas, estagnação (o número de achados não cai em 2 rodadas seguidas) ou o mesmo achado voltando depois de resolvido.
8. **Peça a aprovação pela caixa de perguntas.** Na descrição: requisitos por prioridade, o que ficou fora, questões pendentes, mapa de fases e resultado da auditoria. Opções: "Aprovar EF e plano (Recomendado)", "Ajustar a EF", "Ajustar as fases". Se a auditoria não convergiu, diga isso e ofereça "Ajustar e auditar de novo (Recomendado)" ou "Aprovar com os achados registrados como risco".
9. **Feche.** Com a aprovação: EF com status "Aprovada", versão 1.0, data e aprovador no controle de mudanças. Troque o mapa preliminar do plano pelas fases definidas (mostre o diff antes). Commit, push e PR com base em `main`. Diga o próximo passo: em projeto existente, `/corrigir-e-revisar` (a fase de correção do código atual); depois, `/executar-plano`.

## Mudança de requisito (`mudanca`)

1. Registre a mudança no controle de mudanças da EF: nova versão, data, o que muda, motivo e impacto.
2. Peça a aprovação pela caixa de perguntas.
3. Antes de aprovar, rode a auditoria do passo 7 só sobre o que mudou e o que depende disso.
4. Aprovada, atualize EF e plano no mesmo commit. Tarefa já entregue ou concluída que a mudança afeta gera tarefa nova; nunca é reaberta em silêncio.

## Nunca

- Inventar requisito, número ou regra que ninguém disse.
- Dar a EF por aprovada sem a resposta do usuário.
- Mudar uma EF aprovada sem o controle de mudanças.
- Escrever código ou mexer em arquivo fora de `docs/`.
- Pôr segredo, dado de e-mail, chat ou WhatsApp na EF.
- Fazer force push ou push direto na `main`.
