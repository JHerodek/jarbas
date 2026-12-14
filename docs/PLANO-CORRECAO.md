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
| 1 | F-2 | `onedrive_folder` e canal WhatsApp não entram em `registrar_extensoes()`; `OneDriveFolderConnector()` sem raiz lê o diretório atual | Ninguém busca esses itens pelo registro nem instancia o conector sem raiz (o app os monta direto, com a pasta configurada); sem cenário que falhe hoje. |

## Corrigidos

| Rodada | Tarefa | ID de origem | Resumo |
|---|---|---|---|
| 1 | FC-r1-T01 | F-1 | `list_models` do roteador anuncia nuvem e Foundry juntos |
| 1 | FC-r1-T02 | L-1 | Marcadores de histórico só cortam no início da linha (ou com contexto no meio) |
| 1 | FC-r1-T03 | L-2 | Telefone não casa dentro de número maior |
| 1 | FC-r1-T04 | L-3 / F-3 | `neutralizar` em `preparar_para_motor` e no prompt da reunião |
| 1 | FC-r1-T05 | L-4 | `campos` que não é mapa vira recusa |
| 1 | FC-r1-T06 | L-5 / F-4 | Exceção inesperada no login M365 vira estado `erro` |
| 1 | FC-r1-T07 | L-6 | `validar_horario` usa `fullmatch` |

## Rodadas

## Rodada 1

Commit 4369772. Achados: L-1 a L-6 (`cacador-logica`) e F-1 a F-4 (`cacador-fluxos`). F-3 = L-3 e F-4 = L-5 (duplicatas).

| ID | Gravidade | Ação |
|---|---|---|
| F-1 | alta | confirmado (`list_models` do roteador só anuncia o Foundry sem rede, e o OpenJarvis vai direto à nuvem) |
| L-1 | média | confirmado (reproduzido) |
| L-2 | média | confirmado (reproduzido) |
| L-3 / F-3 | média | confirmado (quatro caminhos sem neutralizar `<` e `>`) |
| L-4 | baixa | confirmado |
| L-5 / F-4 | baixa | confirmado |
| L-6 | baixa | confirmado (reproduzido) |
| F-2 | média | descartado (ver tabela) |

- [x] **FC-r1-T01** Roteador anuncia modelos da nuvem e locais · alta · origem: F-1
  - Defeito: sem rede e com a sonda vencida, `list_models()` só devolve o Foundry; o OpenJarvis manda `gemini-2.5-flash` direto ao Google, sem fallback.
  - Arquivos: `src/alfred/engines/router.py`; `tests/engines/test_router.py`.
  - Aceite: `tests/engines/test_router.py::test_list_models_inclui_nuvem_sem_rede` falha antes e passa depois.
- [x] **FC-r1-T02** Limpeza só corta marcador de histórico no início de linha · média · origem: L-1
  - Defeito: "preciso de: relatório" e "Fornecedores -- veja" são cortados.
  - Arquivos: `src/alfred/text/cleanup.py`; `tests/text/test_cleanup.py`.
  - Aceite: `tests/text/test_cleanup.py::test_texto_com_de_dois_pontos_no_meio_fica_intacto` falha antes e passa depois.
- [x] **FC-r1-T03** Telefone não corrompe números longos · média · origem: L-2
  - Defeito: protocolo de 14 dígitos vira `[telefone]3456`.
  - Arquivos: `src/alfred/text/cleanup.py`; `tests/text/test_cleanup.py`.
  - Aceite: `tests/text/test_cleanup.py::test_numero_longo_nao_vira_telefone` falha antes e passa depois.
- [x] **FC-r1-T04** Neutralizar `<` e `>` nos prompts de reunião, Teams e e-mail · média · origem: L-3 / F-3
  - Defeito: `</dados>` em fala, mensagem ou e-mail fecha o bloco de dados.
  - Arquivos: `src/alfred/text/cleanup.py` (dentro de `preparar_para_motor`), `meeting_summary.py`; testes em `tests/automations/` e `tests/tools/`.
  - Aceite: `test_prompt_nao_contem_fechamento_de_dados` nos três módulos falha antes e passa depois.
- [x] **FC-r1-T05** `campos` que não é mapa vira recusa, não erro 500 · baixa · origem: L-4
  - Arquivos: `src/alfred/tools/documents.py`; `tests/tools/test_documents.py`.
  - Aceite: `test_campos_em_lista_viram_pendencia_recusada` falha antes e passa depois.
- [x] **FC-r1-T06** Login M365 com erro inesperado vira estado `erro` · baixa · origem: L-5 / F-4
  - Arquivos: `src/alfred/configuracoes.py`; `tests/test_configuracoes.py`.
  - Aceite: `test_login_com_excecao_inesperada_vira_erro` falha antes e passa depois.
- [x] **FC-r1-T07** `validar_horario` recusa quebra de linha final · baixa · origem: L-6
  - Arquivos: `src/alfred/automations/scheduler.py`; `tests/automations/test_scheduler.py`.
  - Aceite: `test_horario_com_quebra_de_linha_e_recusado` falha antes e passa depois.
