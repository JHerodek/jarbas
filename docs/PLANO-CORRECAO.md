# Plano de correção do Alfred (fase FC)

Registro da fase de correção, conduzida por `/corrigir-e-revisar`. Dois agentes autônomos e independentes (`cacador-logica` e `cacador-fluxos`) revisam o código em paralelo; a sessão triagem os achados, monta o plano da rodada, corrige e repete até os dois não acharem mais nada.

## Regras da fase

- **Fim da fase:** uma rodada em que os dois agentes respondem `SEM ACHADOS` (ou só trazem itens já descartados na triagem).
- **Só entra defeito com cenário concreto** (entrada → resultado errado). Estilo, refatoração e hipótese não entram.
- **Toda correção tem teste que falha antes e passa depois**, e um commit por tarefa (`Task: FC-rN-TNN`).
- **Um PR por rodada**, com base na `main`.
- **Limite de segurança:** 5 rodadas por execução; ao atingi-lo, a sessão pergunta se continua.
- Pendências que o plano principal já lista como "Pendente" não são defeito.

## Linha de base

Commit 4369772 (2026-12-14): pytest 336 passed; vitest 176 passed (31 arquivos); ruff check e format limpos; mypy sem erros (58 arquivos); smoke 9 passed. Sem falhas na linha de base.

## Descartados

Itens analisados e recusados. Os agentes recebem esta tabela para não repetir; um item reaparece só com cenário novo.

| Rodada | ID | Achado | Motivo |
|---|---|---|---|

## Corrigidos

| Rodada | Tarefa | ID de origem | Resumo |
|---|---|---|---|

## Rodadas

_(cada rodada acrescenta aqui `## Rodada N` com a tabela de achados e as tarefas `FC-rN-TNN`)_
