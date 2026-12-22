# Regras de fases e subfases

Toda fase existe para levar o Alfred até produção. A fase final de implementação em produção é sempre a última.

| Fase | Nome | Executor |
|---|---|---|
| 0 | Especificação: `0-1` EF e auditoria; `0-2` correção do código existente | `/especificar` (Opus); `/corrigir-e-revisar pre` |
| 1 | Fundação de produção: instalador, smoke test do instalador, CI | `/executar-plano` (Haiku) |
| 2 a N | Desenvolvimento, com subfases | `/executar-plano` (Haiku) |
| N+1 | Correção (`FC`) | `/corrigir-e-revisar` (Sonnet; auditores Opus) |
| N+2 | Validação e limpeza (`FV`) | `/validar-e-limpar` (Sonnet) |
| N+3 | Implementação em produção (`FP`) | `/implantar` (Opus) |

## Regras

- **Fase de desenvolvimento é entrega, não camada.** Cada uma agrupa requisitos que, juntos, entregam algo usável, em ordem de prioridade e de dependência. Não crie "fase do banco" nem "fase da interface".
- **Subfases** organizam uma fase com etapas distintas ou mais de ~6 tarefas. Profundidade máxima: fase → subfase → tarefa.
- **Numeração:** `Fase 3`, subfase `3-2`, tarefa `F3-2-T01` (ou `F3-T01` sem subfase). As fases finais mantêm os prefixos `FC`, `FV` e `FP`.
- **Toda fase e subfase declara:** objetivo, requisitos da EF, entregável, onde roda ao terminar (local, homologação ou produção), critério de aceite verificável, dependências e estimativa (ou `[PREENCHER]`).
- **Toda fase de desenvolvimento termina com o instalador de teste gerado** pelo `release.yml` (pré-release), com os critérios de aceite dos requisitos dela passando.
- **Rastreabilidade:** toda tarefa aponta para requisito, "fundação" ou "adequação"; todo requisito P0 e P1 tem tarefa.
- **Antes da EF aprovada,** o mapa de fases é preliminar e o `/executar-plano` não começa. (O plano atual foi marcado "Aprovado" pelo usuário; a EF ainda será escrita por este fluxo.)
- **Adequação nunca vem junto com mudança de comportamento.** Mover pasta ou renomear é PR próprio.
- **Dependências só apontam para IDs que existem** e nunca formam ciclo.
