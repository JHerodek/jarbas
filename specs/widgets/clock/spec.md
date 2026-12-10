# Relógio — spec

- **Tipo:** widget
- **Status:** rascunho
- **Tarefas no plano:** F5-T03

## Objetivo

Mostrar a hora e a data de hoje em um cartão pequeno, sempre certo, para o usuário olhar sem perguntar ao Jarbas.

## Escopo

- **Dentro:** hora (HH:MM, com segundos opcionais), data por extenso em pt-BR, atualização sem reiniciar o widget, fuso horário do próprio computador.
- **Fora:** alarmes (ficam no pomodoro, se for o caso); fusos de outros países; sincronização com servidor de hora.

## Histórias de usuário

- Como usuário, quero ver a hora no painel, para não precisar perguntar.

## Comportamento

- Mostra a hora no formato `HH:MM` e a data em pt-BR, por exemplo "quinta-feira, 10 de dezembro".
- Atualiza a cada segundo enquanto estiver aberto; ao fechar, para de atualizar.
- Usa a mesma fonte de hora da ferramenta `get_time`, para que o relógio e a resposta de voz "que horas são" nunca divirjam.

## Critérios de aceite

- **AC001:** com relógio simulado em 15:42 de uma data, o cartão mostra "15:42" e a data em pt-BR — verificado por `tests/widgets/test_clock.py`.
- **AC002:** ao avançar o relógio simulado um segundo, o cartão atualiza — verificado por `tests/widgets/test_clock.py`.
- **AC003:** ao fechar o widget, o temporizador de atualização para — verificado por `tests/widgets/test_clock.py`.

## Motores e ferramentas

- Não usa motor. Lê a hora pela mesma função usada por `get_time` no registro.
- Funciona offline e com qualquer motor.

## Segurança

- **Lê:** hora do sistema. Nada do usuário.
- **Grava:** nada.
- **Executa ações:** nenhuma.
- **Nunca vai ao motor:** nada.

## Dados

- Nenhum dado novo. Não precisa de migração.

## Questões em aberto

- Nenhuma.
