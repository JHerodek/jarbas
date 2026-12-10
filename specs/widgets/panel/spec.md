# Painel de widgets — spec

- **Tipo:** feature
- **Status:** rascunho
- **Tarefas no plano:** F5-T01, F5-T02, F5-T08

## Objetivo

Dar um lugar único para abrir, fechar e posicionar os widgets (relógio, calculadora, pomodoro, editor Markdown, terminal) sem sair da janela principal, lembrando onde o usuário deixou cada um.

## Escopo

- **Dentro:** painel dentro da janela principal, com cartões arrastáveis; abrir e fechar cada widget por clique; salvar a posição de cada widget no SQLite local; restaurar a posição ao reabrir o Jarbas; ações de painel expostas como ferramentas do registro (`open_widget`, `close_widget`, `close_all_widgets`) para os três motores e para os comandos de voz (F5-T08).
- **Fora:** janelas flutuantes separadas do Qt (decisão de F5-T01: painel dentro da janela principal); widgets de terceiros; instalação de widgets pelo usuário; abrir widget com mais de uma instância.

## Histórias de usuário

- Como usuário, quero abrir um widget pelo painel, para usar a ferramenta sem trocar de janela.
- Como usuário, quero arrastar um widget para o canto que preferir, para ele ficar onde eu gosto.
- Como usuário, quero que o Jarbas lembre a posição dos widgets, para não arrumar tudo a cada vez.
- Como usuário, quero fechar todos os widgets de uma vez, para limpar a tela.

## Comportamento

- O painel fica na área lateral da janela principal, ao lado do rosto e do chat, e mostra a lista de widgets disponíveis.
- Clicar em um item da lista abre o widget como cartão no painel. Clicar de novo, ou no botão de fechar do cartão, fecha o widget.
- Um widget só tem uma instância aberta. Abrir de novo um widget já aberto apenas o traz para o topo.
- Arrastar o cartão muda a posição. A posição é gravada quando o arrasto termina, não a cada pixel.
- Posição é guardada em coordenadas relativas à área do painel, para sobreviver a mudanças de tamanho da janela.
- Se a posição salva cair fora da área visível (janela menor, monitor diferente), o cartão é puxado para dentro da área.
- Fechar um widget não apaga a posição dele: ao reabrir, volta ao lugar anterior.
- Um widget que lança exceção é fechado e o painel mostra uma mensagem curta em pt-BR; os outros widgets continuam abertos.

## Critérios de aceite

- **AC001:** clicar em um item da lista abre o widget correspondente no painel — verificado por `tests/widgets/test_panel.py`.
- **AC002:** abrir um widget já aberto não cria segunda instância — verificado por `tests/widgets/test_panel.py`.
- **AC003:** fechar um widget o remove do painel e mantém a posição salva — verificado por `tests/widgets/test_panel.py`.
- **AC004:** arrastar um cartão grava a posição no SQLite; um novo painel no mesmo banco restaura essa posição — verificado por `tests/widgets/test_panel.py` com banco em `tmp_path`.
- **AC005:** posição salva fora da área visível é ajustada para dentro da área — verificado por `tests/widgets/test_panel.py`.
- **AC006:** `close_all_widgets` fecha todos os cartões sem apagar posições salvas — verificado por `tests/widgets/test_panel.py`.
- **AC007:** exceção de um widget fecha só esse widget e não derruba o painel — verificado por `tests/widgets/test_panel.py` com widget de teste que falha.
- **AC008:** a migração que cria a tabela de posições tem `up` e `down` e os dois funcionam em `tmp_path` — verificado por `tests/storage/test_migrations.py`.
- **AC009:** as ferramentas `open_widget`, `close_widget` e `close_all_widgets` estão no registro, com nome de widget validado contra a lista fechada (nome desconhecido é rejeitado) — verificado por `tests/widgets/test_widget_commands.py`.

## Motores e ferramentas

- Não precisa de motor para funcionar. Os motores e a voz só acionam as ferramentas listadas em AC009, que são as mesmas para Claude, Gemini e Gemma.
- Nenhum widget é exposto como ferramenta de escrita de texto ou de execução. O terminal (ver `specs/widgets/terminal/spec.md`) fica fora do registro.
- Funciona offline e com o motor reserva.

## Segurança

- **Lê:** posições salvas no SQLite local (tabela de posições).
- **Grava:** só a posição de cada widget, no banco do diretório de dados.
- **Executa ações:** abrir e fechar cartões. Nenhuma ação de arquivo ou de sistema.
- **Confirmação:** não há ação irreversível neste painel.
- **Nunca vai ao motor:** nada além do nome do widget aberto ou fechado, que é a própria ação pedida.

## Dados

- Nova tabela `widget_positions` (`widget_id` texto, chave primária; `x` e `y` reais, relativos ao painel) numa migração numerada e reversível. A migração usa o próximo número livre depois das existentes (hoje `0002_settings`).

## Questões em aberto

- Nenhuma no momento. A forma de exibição (painel dentro da janela principal) foi decidida em F5-T01.
