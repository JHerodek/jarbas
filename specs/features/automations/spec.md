# Automações agendadas — spec

- **Tipo:** feature
- **Status:** rascunho
- **Tarefas no plano:** F6-T01, F6-T02, F6-T03, F6-T04, F6-T05, F6-T06

## Objetivo

Deixar o Jarbas executar tarefas recorrentes sozinho, no horário certo, como um relatório semanal ou um lembrete de três em três horas, e registrar o que aconteceu em cada execução. O usuário define a tarefa uma vez; o Jarbas cuida do horário.

## Escopo

- **Dentro:** modelo de automação com passos em ordem; agenda diária, semanal, mensal ou por intervalo, com 1 a 3 horários por dia nas agendas de horário fixo; executor que roda os passos pelo registro de ferramentas e pelo roteador de motores; agendador interno que dispara enquanto o Jarbas está aberto; recuperação de execuções perdidas ao iniciar; log de cada execução; interface para listar, criar, pausar, rodar agora, ver log e apagar.
- **Fora:** agendamento com o Jarbas fechado (Agendador de Tarefas do Windows, decisão em aberto de F6-T04); automação que chama serviço externo com credencial digitada na tela (só variável de ambiente); automação criada pelo motor sem aprovação do usuário (rascunho de F7-T08 nasce desativado); execução em VPS ou pelo celular; disparo por evento (ex.: arquivo novo em pasta).

## Histórias de usuário

- Como usuário, quero que uma tarefa rode todo dia às 9h e às 18h, para receber o resumo sem lembrar de pedir.
- Como usuário, quero uma automação semanal, na segunda às 8h, para acompanhar a semana sem abrir nada.
- Como usuário, quero uma automação mensal, no dia 1 às 7h, para fechar o mês.
- Como usuário, quero uma automação a cada 2 horas, para acompanhar algo que muda ao longo do dia.
- Como usuário, quero pausar uma automação sem apagá-la, para retomá-la depois.
- Como usuário, quero rodar uma automação agora, para testar antes de esperar o horário.
- Como usuário, quero ver o log de cada execução, para saber se deu certo e onde falhou.
- Como usuário, quero que as execuções que faltaram, enquanto o Jarbas estava fechado, sejam feitas quando ele abrir, para não perder o trabalho do período.

## Modelo de automação

Uma automação tem:

- **Nome:** texto curto, em pt-BR.
- **Passos:** lista ordenada de um ou mais passos. Cada passo é de um destes tipos:
  - **script:** nome de um script cadastrado na configuração (`run_script`), com argumentos literais. Argumentos são texto, nunca passados por shell.
  - **motor:** instrução em texto para o motor ativo (Claude, Gemini ou Gemma), que usa as mesmas ferramentas do chat.
  - **ferramenta de leitura:** `list_dir`, `read_file` ou `get_time`, com argumentos validados pelo registro.
- **Agenda:** uma das formas da seção "Agenda".
- **Ativa:** ligada ou pausada.
- **Versão aprovada:** os passos e a agenda que o usuário aprovou por último (ver "Aprovação").
- **Variáveis de segredo:** nomes de variáveis de ambiente que os passos podem usar (ex.: `RELATORIO_SMTP_SENHA`). O nome é gravado; o valor nunca é.

## Agenda

Horários são locais, no fuso do Windows. Todas as formas aceitam **1 a 3 horários por dia** nas agendas de horário fixo.

| Forma | Campos | Exemplo |
|---|---|---|
| Diária | 1 a 3 horários | "todo dia às 9h e às 18h" |
| Semanal | dias da semana (1 a 7) e 1 a 3 horários por dia | "segunda e quinta às 8h" |
| Mensal | dia do mês (1 a 28) e 1 a 3 horários por dia | "dia 1 às 7h" |
| Intervalo | intervalo em minutos ou horas, a partir da criação | "a cada 2 horas" |

- O dia 29 a 31 não é aceito na agenda mensal: evita pular meses. Quem precisa do fim do mês usa o dia 28 ou uma agenda diária com regra no passo.
- Intervalos mínimos: 15 minutos. Intervalo menor é recusado na tela com aviso.
- Horário que não existe (ex.: 2h30 no dia da mudança de horário de verão) dispara na primeira hora válida seguinte.

## Comportamento

### Execução agendada

1. O agendador interno calcula a próxima ocorrência de cada automação ativa.
2. Na hora, cria uma execução e a põe na fila da automação.
3. Cada automação roda uma execução por vez. Se a ocorrência chega com outra em curso, a nova espera na fila, na ordem do horário.
4. O executor roda os passos em ordem. Cada passo usa o registro de ferramentas e, no passo de motor, o roteador de motores (com troca automática Claude → Gemini → Gemma).
5. Se um passo falha, a execução para: os passos seguintes não rodam, e a execução fica como `falhou`, com o número do passo e o motivo.
6. Ao terminar, a execução é gravada no log com status `ok` ou `falhou`, horário de início e fim, motor usado em cada passo de motor e um resumo curto da saída.

### Execução perdida

- Ocorrência perdida é um horário que passou com o Jarbas fechado, enquanto a automação estava ativa.
- Ao iniciar, o Jarbas **roda todas as ocorrências perdidas, em sequência, na ordem do horário**, antes de voltar às ocorrências novas.
- Cada execução perdida é gravada no log com a marca `perdida`, para o usuário distinguir da execução no horário.
- Automação pausada não acumula ocorrências perdidas: ao ser religada, a próxima ocorrência é a primeira depois da religação.
- Não há limite de execuções perdidas por automação (decisão do usuário, em F6-T01). O log mostra cada uma.

### Aprovação

- Ao criar a automação, o usuário vê os passos e a agenda na tela e aprova. A aprovação grava a versão aprovada.
- Qualquer mudança nos passos ou na agenda exige nova aprovação na tela antes de voltar a rodar.
- Pausar, religar, renomear e apagar não exigem nova aprovação.
- Execuções agendadas rodam os passos aprovados **sem nova confirmação**. Por isso, passos de gravação de arquivo e de script só são aceitos depois de aprovados na tela.
- Uma automação sem aprovação ou com a versão aprovada diferente dos passos atuais não roda: fica como `aguardando aprovação` e aparece na tela.

### Pausa, execução manual e apagar

- **Pausar:** para as ocorrências futuras. Execução em curso termina.
- **Rodar agora:** cria uma execução manual, marcada `manual`, na fila da automação. Usa a versão aprovada.
- **Apagar:** remove a automação e o log dela, depois de confirmação na tela.

### Interface

- Lista de automações com nome, próxima execução, último status e botões de pausar, religar, rodar agora e apagar.
- Tela de criação: nome, passos, agenda e aprovação.
- Tela de log: execuções em ordem decrescente, com status, marca `perdida` ou `manual` quando houver, e o passo que falhou.
- O Jarbas avisa na tela quando uma execução está em curso.

### Erros

- IA local (Foundry Local) fora do ar ou modelo ausente, quando o motor é o último recurso: a execução falha no passo de motor com a mensagem do roteador. Nenhuma troca silenciosa para outro tipo de passo.
- Script não cadastrado, pasta fora das permitidas ou variável de ambiente ausente: o passo falha antes de rodar, com o nome da variável (nunca o valor).
- Falha de rede de um motor: a troca automática do roteador é tentada; se todos falham, o passo falha.

## Critérios de aceite

- **AC001:** uma automação criada tem nome, passos, agenda e estado ativa/pausada, e pode ser lida de volta sem perda — verificado por `tests/automations/test_model.py` (F6-T02).
- **AC002:** pausar e religar uma automação, e apagá-la, alteram só o que foi pedido, sem afetar outras automações — verificado por `tests/automations/test_model.py` (F6-T02).
- **AC003:** a migração de automações e de log aplica e desfaz (`up` e `down`) num banco em `tmp_path`, sem tocar o banco real — verificado por `tests/automations/test_model.py` (F6-T02).
- **AC004:** a agenda aceita 1 a 3 horários por dia nas formas diária, semanal e mensal, e recusa dia 29 a 31 e intervalo menor que 15 minutos — verificado por `tests/automations/test_model.py` (F6-T02).
- **AC005:** passos rodam em ordem; se um passo falha, os seguintes não rodam e a execução fica `falhou` com o número do passo — verificado por `tests/automations/test_runner.py` (F6-T03), com fakes.
- **AC006:** um passo de motor que sofre cota troca para o motor reserva no meio da execução e a execução conclui — verificado por `tests/automations/test_runner.py` (F6-T03), com `FakeEngine`.
- **AC007:** cada execução gera uma entrada no log com início, fim, status e motor usado por passo de motor — verificado por `tests/automations/test_runner.py` (F6-T03).
- **AC008:** com relógio simulado, a automação dispara na hora de cada horário da agenda e enfileira a execução — verificado por `tests/automations/test_scheduler.py` (F6-T04).
- **AC009:** execuções perdidas são rodadas em sequência, na ordem do horário, marcadas `perdida`, antes das ocorrências novas — verificado por `tests/automations/test_scheduler.py` (F6-T04), com relógio simulado.
- **AC010:** automação pausada não acumula perdidas; ao religar, a próxima ocorrência é a primeira depois da religação — verificado por `tests/automations/test_scheduler.py` (F6-T04).
- **AC011:** mudança nos passos ou na agenda deixa a automação em `aguardando aprovação`, e ela não roda até nova aprovação — verificado por `tests/automations/test_model.py` (F6-T02) e `tests/automations/test_runner.py` (F6-T03).
- **AC012:** script não cadastrado, pasta fora das permitidas e variável de ambiente ausente fazem o passo falhar antes de rodar, sem mostrar o valor do segredo — verificado por `tests/automations/test_runner.py` (F6-T03).
- **AC013:** a tela lista, cria, pausa, roda agora e mostra o log de cada automação — verificado por `tests/ui/test_automations_view.py` (F6-T05), com pytest-qt offscreen.
- **AC014:** o exemplo de automação gera o relatório esperado a partir de dados sintéticos em `tmp_path` — verificado por `tests/automations/test_example.py` (F6-T06).
- **AC015:** nenhum teste padrão chama motor real, lê o diretório de dados real ou lê variável de segredo real — verificado por `uv run pytest`.

## Motores e ferramentas

- Passo de motor usa o roteador de F3-T06 e o registro de F3-T01. Claude, Gemini e Gemma têm as mesmas ferramentas e as mesmas restrições (constituição, regra 5).
- Passo de script usa `run_script` (F3-T03). Passo de arquivo usa `list_dir` e `read_file` (F3-T02). `write_file` só entra como passo se aprovado na criação.
- Funciona offline quando todos os passos são de script ou de ferramenta de leitura. Passo de motor precisa de um motor; com o Gemma local, funciona offline.
- Automação não cria ferramenta nova.

## Segurança

- **Segredos:** só por variável de ambiente, referenciada pelo nome no passo. O valor nunca entra no banco, no log, na tela, no motor ou em mensagem de erro (constituição, regra 6).
- **Escopo:** arquivos e scripts só dentro de `allowed_folders` e da lista de scripts da configuração (constituição, regra 7).
- **Ações irreversíveis:** gravação e script só rodam se aprovados na criação ou na última alteração, como descrito em "Aprovação". Não há confirmação falada em execução agendada.
- **O que vai ao motor:** o texto do passo de motor e a saída das ferramentas usadas nele, como no chat. Nunca o conteúdo de variável de segredo, nem a lista de outras automações.
- **Passo de motor não ganha poder novo:** a automação não pode pedir ao motor ferramenta fora do registro.
- **Log:** guarda status, horários, motor e um resumo curto. Não guarda valor de segredo nem conteúdo completo de arquivo lido.
- **Dados locais:** tudo no SQLite do diretório de dados do usuário, fora do repositório.

## Dados

- Tabela `automations`: id, nome, passos (JSON), agenda (JSON), ativa, versão aprovada, próxima ocorrência, criada e alterada em.
- Tabela `automation_runs`: id, automação, início, fim, status (`ok`, `falhou`, `aguardando aprovação`), origem (`agendada`, `perdida`, `manual`), passo que falhou, motor por passo, resumo.
- Migração numerada e reversível (`up` e `down`) em F6-T02, dentro do PR. Nada é aplicado no banco real.

## Questões em aberto

- Forma de disparo com o Jarbas fechado (Agendador de Tarefas do Windows) — decisão em F6-T04 (opções: APScheduler dentro do app, recomendado; agendador próprio; Agendador do Windows).
- Biblioteca de agenda — mesma decisão de F6-T04.
- Exemplo de automação entregue — decisão em F6-T06.
- Sem teto de execuções perdidas: se muitas ocorrências faltarem (ex.: automação diária pausada por meses ao fechar o app), o Jarbas roda todas em sequência. Isso é o que foi escolhido em F6-T01; o usuário pode pedir um teto depois.
