# Pomodoro — spec

- **Tipo:** widget
- **Status:** rascunho
- **Tarefas no plano:** F5-T05

## Objetivo

Ajudar o usuário a alternar tempo de foco e pausas, com um aviso falado no fim de cada etapa e um registro do que foi concluído.

## Escopo

- **Dentro:** ciclos configuráveis (duração de foco, pausa curta, pausa longa e quantos focos até a pausa longa); início, pausa, retomada e reinício; aviso falado ao fim de cada etapa, pelo mecanismo de voz do F4; histórico de etapas concluídas no SQLite local.
- **Fora:** lista de tarefas; estatísticas avançadas; sincronização entre computadores; bloqueio de aplicativos.

## Histórias de usuário

- Como usuário, quero um ciclo de foco e pausa com tempos que eu escolho, para trabalhar em blocos.
- Como usuário, quero ouvir o aviso quando a etapa acabar, para não precisar olhar o relógio.
- Como usuário, quero ver quantos ciclos concluí, para acompanhar meu dia.

## Comportamento

- Padrão: foco de 25 min, pausa curta de 5 min, pausa longa de 15 min a cada 4 focos. Todos os valores são editáveis no próprio widget e guardados na configuração.
- Ao fim de cada etapa, o widget registra a etapa concluída e fala uma frase curta (ex.: "Foco concluído. Hora de uma pausa curta."), com a persona de `specs/context.md`.
- Se a voz não estiver disponível, o aviso aparece só na tela, sem erro.
- Reiniciar zera o ciclo atual sem apagar o histórico.
- Fechar o widget com um ciclo em andamento para o relógio; o ciclo não continua em segundo plano.

## Critérios de aceite

- **AC001:** com relógio simulado, um ciclo completo (4 focos, pausas curtas e uma pausa longa) é registrado no histórico na ordem certa — verificado por `tests/widgets/test_pomodoro.py`.
- **AC002:** ao fim de cada etapa, o backend de voz simulado recebe exatamente uma fala com o aviso — verificado por `tests/widgets/test_pomodoro.py`.
- **AC003:** com voz indisponível, a etapa termina normalmente e o aviso fica só na tela — verificado por `tests/widgets/test_pomodoro.py`.
- **AC004:** reiniciar zera o ciclo atual e mantém as etapas já registradas — verificado por `tests/widgets/test_pomodoro.py`.
- **AC005:** o histórico é gravado numa tabela criada por migração numerada, com `up` e `down` testados em `tmp_path` — verificado por `tests/storage/test_migrations.py`.

## Motores e ferramentas

- Não usa motor. Usa o mecanismo de texto→fala do F4 para o aviso, sem chamar motor.
- Não é ferramenta do registro nesta versão (o início por voz fica para F5-T08, se for decidido).
- Funciona offline.

## Segurança

- **Lê:** configuração de tempos e o próprio histórico.
- **Grava:** etapas concluídas (tipo, duração, horário de término) na tabela de histórico do banco local.
- **Executa ações:** toca o aviso falado. Nenhuma ação em arquivo ou sistema.
- **Nunca vai ao motor:** nada do histórico nem da configuração.

## Dados

- Nova tabela `pomodoro_steps` (id, tipo de etapa, duração em segundos, término em UTC) numa migração numerada e reversível, com o próximo número livre depois do painel de widgets.

## Questões em aberto

- Nenhuma.
