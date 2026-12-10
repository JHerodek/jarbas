# Calculadora — spec

- **Tipo:** widget
- **Status:** rascunho
- **Tarefas no plano:** F5-T04

## Objetivo

Fazer contas rápidas (com números em formato brasileiro) sem sair do Jarbas, sem nunca executar a expressão digitada como código.

## Escopo

- **Dentro:** operadores `+`, `-`, `*`, `/`, parênteses, números inteiros e decimais (vírgula ou ponto); histórico curto da sessão, na tela; mensagem clara para erro de sintaxe e divisão por zero.
- **Fora:** funções científicas, variáveis, conversão de unidades, cálculo por voz (não está na tabela de comandos de voz).

## Histórias de usuário

- Como usuário, quero digitar "12,5 * 4 + 3" e ver o resultado, para fazer contas rápidas.
- Como usuário, quero ver uma mensagem clara quando a conta estiver errada, para corrigir sem adivinhar.

## Comportamento

- Campo de expressão e campo de resultado. Enter calcula.
- Aceita vírgula ou ponto como separador decimal; o resultado sai com vírgula.
- Precedência usual: `*` e `/` antes de `+` e `-`; parênteses mudam a ordem.
- Divisão por zero mostra "Não é possível dividir por zero." e não fecha o widget.
- Expressão inválida mostra "Expressão incompleta ou inválida." e mantém o texto digitado para correção.
- Qualquer texto que não seja número, operador ou parêntese é recusado, sem avaliação.

## Critérios de aceite

- **AC001:** "12,5 * 4 + 3" resulta em "53" e "10 / 4" resulta em "2,5" — verificado por `tests/widgets/test_calculator.py`.
- **AC002:** precedência e parênteses seguem a regra usual ("2 + 3 * 4" = 14; "(2 + 3) * 4" = 20) — verificado por `tests/widgets/test_calculator.py`.
- **AC003:** divisão por zero e expressão incompleta mostram a mensagem certa e não levantam exceção — verificado por `tests/widgets/test_calculator.py`.
- **AC004:** expressão maliciosa como `__import__('os').system('calc')`, `open('x')` ou `1; import os` é rejeitada sem executar nada — verificado por `tests/widgets/test_calculator.py`, que confere também que o módulo não chama `eval`, `exec` nem `subprocess`.

## Motores e ferramentas

- Não usa motor. A avaliação é um parser próprio ou um `ast` restrito a números e operadores, nunca `eval`.
- Não é ferramenta do registro nesta versão.
- Funciona offline.

## Segurança

- **Lê:** o texto digitado no próprio widget.
- **Grava:** nada.
- **Executa ações:** avalia a expressão como aritmética, sem código.
- **Nunca vai ao motor:** a expressão nem o resultado.

## Dados

- Nenhum dado persistido. O histórico vive só na sessão do widget.

## Questões em aberto

- Nenhuma.
