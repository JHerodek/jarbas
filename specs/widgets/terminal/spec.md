# Terminal embutido — spec

- **Tipo:** widget
- **Status:** rascunho
- **Tarefas no plano:** F5-T07

## Objetivo

Dar ao usuário um terminal dentro do Jarbas para ele digitar comandos por conta própria, sem que a voz nem os motores de IA escrevam nele.

## Escopo

- **Dentro:** um processo de shell iniciado pelo próprio usuário, entrada pelo teclado, saída na tela, encerramento do processo ao fechar o widget.
- **Fora:** qualquer forma de voz, motor ou ferramenta do registro escrevendo no terminal; abas múltiplas; ler a saída do terminal para o motor; histórico de comandos gravado em disco.

## Histórias de usuário

- Como usuário, quero um terminal dentro do Jarbas, para rodar comandos sem trocar de janela.
- Como usuário, quero ter certeza de que o Jarbas não digita nada no terminal por mim, para não ter surpresas.

## Comportamento

- Abrir o widget inicia um shell. Fechar o widget encerra o shell.
- O shell começa na primeira pasta de `allowed_folders` da configuração; se não houver nenhuma, começa na pasta do próprio usuário e a tela avisa isso.
- Só o teclado do usuário, com foco no widget, envia texto ao shell.
- A saída do shell é mostrada na tela e não é enviada a nenhum motor.

## Critérios de aceite

- **AC001:** nenhuma ferramenta do registro tem acesso ao processo do terminal — verificado por `tests/widgets/test_terminal.py`, que confere o registro e a ausência de referência ao terminal nas ferramentas.
- **AC002:** a entrada digitada chega ao processo do shell e a saída volta ao widget — verificado por `tests/widgets/test_terminal.py` (marcado `windows`).
- **AC003:** fechar o widget encerra o processo do shell — verificado por `tests/widgets/test_terminal.py` (marcado `windows`).
- **AC004:** a saída do terminal nunca chega ao motor nem ao registro de ferramentas — verificado por `tests/widgets/test_terminal.py`.

## Motores e ferramentas

- Nenhuma ferramenta do registro usa o terminal. Os motores não têm acesso a ele.
- Não funciona com o motor reserva porque não usa motor.
- Funciona offline.

## Segurança

- **Lê:** o que o usuário digita no widget.
- **Grava:** nada em arquivo. A saída fica só na tela.
- **Executa ações:** o shell escolhido, iniciado pelo usuário, com o que ele digita. Esta é a única superfície de execução de comandos do Jarbas, e ela é de propósito do usuário, não de voz nem de motor.
- **Confirmação:** não há, porque é o usuário digitando.
- **Nunca vai ao motor:** nada da sessão do terminal.

## Dados

- Nenhum dado persistido.

## Questões em aberto

- **Shell:** PowerShell ou cmd. Pergunta a ser feita na tarefa F5-T07, com a recomendação (PowerShell, padrão atual do Windows).
