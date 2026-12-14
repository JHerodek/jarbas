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
| 2 | FC-r2-T01 | L-1 / F-1 (r2) | Prévia de `responder_email` vem do e-mail aberto pelo `id`; `id` validado |
| 2 | FC-r2-T02 | L-2 (r2) | Menção só casa `@Nome` inteiro |
| 2 | FC-r2-T03 | L-3 (r2) | Evento sem `data-id` usa início e título como id |
| 2 | FC-r2-T04 | L-4 (r2) | `campo_curto` não corta histórico; agenda mostra o título inteiro |
| 2 | FC-r2-T05 | L-5 (r2) | Campo da pasta mantém o texto digitado |
| 2 | FC-r2-T06 | L-6 (r2) | `resolver` recusa caractere nulo |
| 3 | FC-r3-T01 | F-1 (r3) | `alfred` sobe sem chave do Gemini (`ErroChaveAusente`), com a tela de configurações e o Foundry |
| 3 | FC-r3-T02 | L-1 (r3) | ` -- ` no meio da linha só corta resto de até 4 palavras sem pontuação final |
| 3 | FC-r3-T03 | L-2 (r3) | Primeiro parágrafo selecionado não conta a quebra de linha |
| 4 | FC-r4-T01 | L-1 (r4) | Testes de `main` restauram `GEMINI_API_KEY` (setenv antes do delenv) |
| 5 | FC-r5-T01 | F-1 (r5) | `executor` de `responder_email` reabre o e-mail e recusa se falhar |
| 5 | FC-r5-T02 | F-2 (r5) | Tela lê só o ambiente original do usuário |
| 5 | FC-r5-T03 | L-1 (r5) | `_achar_recap` segue para a próxima reunião de mesmo título e dia |
| 6 | FC-r6-T01 | L-1 (r6) | `ler_mensagens` guarda as `limite` mais recentes |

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
  - Arquivos: `src/alfred/configuracoes.py`; `tests/test_settings_routes.py`.
  - Aceite: `test_login_com_excecao_inesperada_vira_erro` falha antes e passa depois.
- [x] **FC-r1-T07** `validar_horario` recusa quebra de linha final · baixa · origem: L-6
  - Arquivos: `src/alfred/automations/scheduler.py`; `tests/automations/test_scheduler.py`.
  - Aceite: `test_horario_com_quebra_de_linha_e_recusado` falha antes e passa depois.


## Rodada 2

Commit a24c53c. Achados: L-1 a L-6 (`cacador-logica`) e F-1 (`cacador-fluxos`). F-1 = L-1 (duplicata). Todos confirmados (reproduzidos ou lidos no código).

| ID | Gravidade | Ação |
|---|---|---|
| L-1 / F-1 | média | confirmado; decisão do usuário em "Decisões tomadas" (FC-r2-T01) |
| L-2 | baixa | confirmado |
| L-3 | baixa | confirmado |
| L-4 | baixa | confirmado (reproduzido) |
| L-5 | baixa | confirmado |
| L-6 | baixa | confirmado (reproduzido) |

- [x] **FC-r2-T01** Prévia de `responder_email` vem do e-mail real, e `id` é validado · média · origem: L-1 / F-1
  - Defeito: a prévia mostra remetente e assunto dados pelo motor, mas o envio usa o `id`; `id` com `../` ou `?` navega a outra página do Outlook.
  - Arquivos: `src/alfred/tools/email_reply.py`; `tests/tools/test_email_reply.py`.
  - Aceite: `test_previa_usa_o_email_real_e_ignora_remetente_do_motor` e `test_id_invalido_e_recusado` falham antes e passam depois.
- [x] **FC-r2-T02** Menção no Teams só casa `@Nome` inteiro · baixa · origem: L-2
  - Arquivos: `src/alfred/automations/teams_summary.py`; `tests/automations/test_teams_summary.py`.
  - Aceite: `test_mencao_nao_casa_nome_parcial_nem_email` falha antes e passa depois.
- [x] **FC-r2-T03** Eventos sem `data-id` no mesmo horário não se fundem · baixa · origem: L-3
  - Arquivos: `src/alfred/connectors/outlook_calendar_web.py`; teste em `tests/connectors/`.
  - Aceite: `test_eventos_sem_id_no_mesmo_horario_ficam_os_dois` falha antes e passa depois.
- [x] **FC-r2-T04** Campos curtos não passam pelo corte de histórico · baixa · origem: L-4
  - Arquivos: `src/alfred/text/cleanup.py` (`campo_curto`), `email_summary.py`, `agenda.py`, `teams_summary.py`; testes em `tests/text/` e `tests/automations/`.
  - Aceite: `test_campo_curto_nao_corta_enviado_de_novo` falha antes e passa depois.
- [x] **FC-r2-T05** Campo da pasta do OneDrive mantém o texto digitado ao alternar integração · baixa · origem: L-5
  - Arquivos: `frontend/src/components/configuracoes/ConfiguracoesAlfred.tsx`; teste vitest ao lado.
  - Aceite: o teste vitest novo falha antes e passa depois.
- [x] **FC-r2-T06** `PastaOneDrive.resolver` recusa caractere nulo · baixa · origem: L-6
  - Arquivos: `src/alfred/connectors/onedrive_folder.py`; `tests/connectors/test_onedrive_folder.py`.
  - Aceite: `test_resolver_recusa_caractere_nulo` falha antes e passa depois.


## Rodada 3

Commit 8e313b1 (já na `main`). Achados: L-1 e L-2 (`cacador-logica`) e F-1 (`cacador-fluxos`). Todos confirmados (L-2 reproduzido; F-1 e L-1 lidos no código e reproduzidos pelo agente). Decisões do usuário em "Decisões tomadas" do plano principal.

| ID | Gravidade | Ação |
|---|---|---|
| F-1 | média | confirmado: sem chave do Gemini o `alfred` sai antes de subir a tela de configurações |
| L-1 | média | confirmado: ` -- ` no meio da linha corta frase normal (cenário parcialmente novo; a rodada 1 só tratou `De:`) |
| L-2 | baixa | confirmado (reproduzido): parágrafo de 4000 caracteres vira trecho vazio |

- [x] **FC-r3-T01** Subir o Alfred mesmo sem chave do Gemini · média · origem: F-1
  - Defeito: `main` encerra com código 1 quando falta `GEMINI_API_KEY`, mas a mensagem manda usar a tela de configurações, que só existe com o app no ar.
  - Arquivos: `src/alfred/engines/presets.py` (`ErroChaveAusente`), `src/alfred/engines/__init__.py`, `src/alfred/app.py`; testes em `tests/engines/test_presets.py` e `tests/smoke/`.
  - Aceite: `test_main_sobe_sem_chave` e `test_resolver_sem_chave_levanta_erro_com_modelo` falham antes e passam depois.
- [x] **FC-r3-T02** ` -- ` no meio da linha só corta resto curto · média · origem: L-1
  - Arquivos: `src/alfred/text/cleanup.py`; `tests/text/test_cleanup.py`.
  - Aceite: `test_traco_duplo_no_meio_da_frase_mantem_o_resto` falha antes e passa depois.
- [x] **FC-r3-T03** Parágrafo do tamanho do orçamento não vira trecho vazio · baixa · origem: L-2
  - Arquivos: `src/alfred/automations/document_summary.py`; `tests/automations/test_document_summary.py`.
  - Aceite: `test_paragrafo_do_tamanho_do_orcamento_e_escolhido` falha antes e passa depois.


## Rodada 4

Commit 86960f0 (já na `main`). `cacador-fluxos`: SEM ACHADOS. `cacador-logica`: 1 achado, confirmado (reproduzido: sem a correção, `test_chave_do_ambiente_nao_vaza_entre_testes` falha).

| ID | Gravidade | Ação |
|---|---|---|
| L-1 | baixa | confirmado: `test_main_usa_chave_guardada_e_sobe_servidor` deixa `GEMINI_API_KEY` em `os.environ` quando a variável não existia |

- [x] **FC-r4-T01** Testes de `main` restauram `GEMINI_API_KEY` · baixa · origem: L-1
  - Defeito: `monkeypatch.delenv(raising=False)` não registra nada quando a variável não existe; o `main()` grava a chave em `os.environ` e ela vaza para os testes seguintes.
  - Arquivos: `tests/smoke/test_app_starts.py`.
  - Aceite: `tests/smoke/test_app_starts.py::test_chave_do_ambiente_nao_vaza_entre_testes` falha antes e passa depois.


## Rodada 5

Commit 8aaf626 (PR JHerodek/jarbas#154 ainda aberto, então estas correções entram na mesma branch). `cacador-fluxos`: 2 achados (F-1, F-2); `cacador-logica`: 1 achado (L-1). Todos confirmados no código.

| ID | Gravidade | Ação |
|---|---|---|
| F-1 | média | confirmado: com a prévia de `responder_email` falhando, a pendência ainda nasce e o `executor` enviaria a um destinatário que o usuário não viu (efeito da correção FC-r2-T01) |
| F-2 | baixa | confirmado: `preparar_ambiente` copia a chave guardada para `os.environ` e a tela a lê como variável do usuário |
| L-1 | baixa | confirmado: `_achar_recap` devolve `None` na primeira reunião de mesmo título e dia sem recap e nunca olha a seguinte |

- [x] **FC-r5-T01** `executor` de `responder_email` reabre o e-mail e recusa se falhar · média · origem: F-1
  - Arquivos: `src/alfred/tools/email_reply.py`; `tests/tools/test_email_reply.py`.
  - Aceite: `test_confirmar_nao_envia_se_o_email_nao_abre_na_hora_do_envio` falha antes e passa depois.
- [x] **FC-r5-T02** A tela só trata como variável do usuário o ambiente original · baixa · origem: F-2
  - Arquivos: `src/alfred/app.py` (`ambiente` em `construir_app`, cópia de `os.environ` antes de `preparar_ambiente`); `tests/smoke/test_app_starts.py`.
  - Aceite: `test_tela_nao_trata_a_chave_guardada_como_variavel_do_usuario` falha antes e passa depois.
- [x] **FC-r5-T03** Recap procurado em todas as reuniões de mesmo título e dia · baixa · origem: L-1
  - Arquivos: `src/alfred/connectors/teams_transcripts.py`; `tests/connectors/test_teams_transcripts.py`.
  - Aceite: `test_segunda_reuniao_de_mesmo_titulo_e_dia_com_recap_e_baixada` falha antes e passa depois.

## Rodada 6

Commit 502d12f (PR JHerodek/jarbas#154 ainda aberto; correção na mesma branch). `cacador-fluxos`: SEM ACHADOS. `cacador-logica`: 1 achado, confirmado pelo contrato do código (lista cronológica; `mensagens_novas` procura o último id e pega o que vem depois). A ordem real do DOM do Teams só se confirma no Windows.

| ID | Gravidade | Ação |
|---|---|---|
| L-1 | média | confirmado: `_ler_mensagens` lê as 30 mensagens mais antigas e descarta as mais novas |

- [x] **FC-r6-T01** `ler_mensagens` guarda as mais recentes quando passa do limite · média · origem: L-1
  - Arquivos: `src/alfred/connectors/teams_web.py`; `tests/connectors/test_teams_web.py`.
  - Aceite: `test_limite_de_mensagens_guarda_as_mais_recentes` falha antes e passa depois.

## Rodada 7

Commit c6c81aa. **Rodada 7: limpa, ambos sem achados.** Fase FC concluída.

Ressalva de cobertura: nesta rodada os agentes leram menos que nas anteriores (`cacador-fluxos`: 3 arquivos; `cacador-logica`: 16 arquivos de `src/alfred`, com cerca de 50 dos 80 arquivos Python de fora). Um primeiro par de agentes da rodada 7 caiu no limite de uso sem entregar nada e foi refeito. A rodada cumpre a regra da fase (os dois responderam `SEM ACHADOS`), mas com leitura mais rasa que as rodadas 3 a 6.

