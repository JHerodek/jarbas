# Mapeamento de ações e sugestões — spec

- **Tipo:** feature
- **Status:** rascunho
- **Tarefas no plano:** F7-T01, F7-T02, F7-T03, F7-T04, F7-T05, F7-T06, F7-T07, F7-T08

## Objetivo

Deixar o Jarbas observar, com a permissão do usuário, como o computador é usado durante um período (ex.: uma semana), para resumir os hábitos e sugerir automações que valham a pena. O usuário liga a observação quando quer; o Jarbas nunca observa por conta própria.

## Escopo

- **Dentro:** sessão de observação ligada e desligada pelo usuário (texto, voz ou botão), com indicador sempre visível; quatro fontes (histórico do Jarbas, apps e janelas, arquivos e pastas, navegador); armazenamento local dos eventos brutos; agregador que transforma eventos em padrões e resumo; sugestões de automação sob pedido, com rascunho desativado; botão "apagar tudo".
- **Fora:** captura de teclas digitadas, conteúdo de telas, conteúdo de arquivos, conteúdo de páginas web, senhas e cookies; envio de eventos brutos a qualquer serviço; observação com o Jarbas fechado; observação de pastas que o usuário não escolheu; criação de automação ativa sem confirmação do usuário.

## Histórias de usuário

- Como usuário, quero dizer "Jarbas, observe minha semana" para que ele aprenda meus hábitos durante a semana.
- Como usuário, quero ver um indicador sempre que a observação estiver ligada, para saber quando estou sendo observado.
- Como usuário, quero desligar a observação por voz, texto ou botão, e que a coleta pare na hora.
- Como usuário, quero escolher as pastas de arquivos que são observadas, para não expor pastas que não quero.
- Como usuário, quero perguntar "Jarbas, o que dá para automatizar?" e receber sugestões com base no que observei.
- Como usuário, quero apagar tudo o que foi observado com um botão, para ter controle sobre meus dados.

## Sessão de observação

- **Estados:** desligada (padrão) ou ligada. Não há terceiro estado oculto.
- **Ligar:** por texto ("Jarbas, observe minha semana"), por voz ou pelo botão. A sessão grava a hora de início.
- **Desligar:** por texto, por voz ou pelo botão. Os coletores param imediatamente; eventos já gravados ficam guardados até o usuário apagar.
- **Indicador:** enquanto a sessão está ligada, a janela principal mostra um indicador visível (ícone e texto "observação ligada") e o painel de voz e texto informa o estado. O indicador acompanha o estado real da sessão, não um cache.
- **Fontes escolhidas:** o usuário liga as fontes na sessão. Por padrão, o histórico do Jarbas fica ativo; as demais precisam de ativação explícita. Arquivos só são observados nas pastas escolhidas pelo usuário, dentro das pastas permitidas da configuração.
- **Coletores:** só rodam com a sessão ligada. Nenhum coletor grava com a sessão desligada.

## Comportamento

### Eventos

Cada evento tem: tipo, fonte, horário, duração (quando aplicável) e um campo de detalhe **restrito à fonte**:

- **Histórico do Jarbas:** nome do comando ou da ação executada, resultado (ok ou falhou) e motor usado. Sem o texto livre digitado ou falado.
- **Apps e janelas:** nome do processo, título da janela ativa e tempo de uso. O título fica só no SQLite local.
- **Arquivos e pastas:** tipo de operação (criado, movido, aberto), nome da pasta observada e extensão do arquivo. O caminho completo fica só no SQLite local.
- **Navegador:** domínio (ex.: `exemplo.com.br`) e horário. Sem caminho, sem consulta de busca e sem título de página.

### Retenção

- Os eventos brutos ficam no SQLite local até o usuário apagar (decisão do usuário, em F7-T01).
- O botão **"apagar tudo"** remove todos os eventos brutos, os resumos agregados e as sessões gravadas. Pede confirmação na tela antes de apagar.
- Nada é apagado sozinho. A tela mostra quantos eventos existem e desde quando.

### Agregação e sugestões (F7-T07 e F7-T08)

- O agregador lê os eventos de um período e gera um **resumo agregado**: sequências repetidas, horários recorrentes e frequência por app, pasta ou domínio.
- "Jarbas, o que dá para automatizar?" envia **só o resumo agregado** ao motor ativo e mostra as sugestões na tela.
- "Criar automação" gera um rascunho em F6 com passos e agenda sugeridos. O rascunho nasce **desativado** e só roda depois de o usuário aprovar na tela (regra de aprovação de `specs/features/automations/spec.md`).

### Erros

- Pasta observada que sumiu ou não está mais permitida: o coletor dela para e a tela avisa, sem parar as outras fontes.
- Banco local cheio ou com erro de gravação: a sessão desliga e a tela informa o motivo.
- Motor indisponível ao gerar sugestões: a tela informa, sem gravar nada no lugar do resumo.

## Critérios de aceite

- **AC001:** a sessão de observação liga e desliga por texto, voz e botão, e o indicador visível acompanha o estado — verificado por `tests/observe/test_session.py` (F7-T02).
- **AC002:** nenhum coletor grava evento com a sessão desligada, e desligar a sessão para a coleta na hora — verificado por `tests/observe/test_session.py` (F7-T02), com fontes simuladas.
- **AC003:** comandos e ações executadas pelo Jarbas viram eventos do histórico durante a sessão ligada e não viram com a sessão desligada — verificado por `tests/observe/test_jarbas_history.py` (F7-T03).
- **AC004:** uma amostra de janela ativa simulada gera evento com processo e duração, e o título fica só no banco local — verificado por `tests/observe/test_windows_activity.py` (F7-T04), com fonte simulada; teste real marcado `windows`.
- **AC005:** operações de arquivo numa pasta de `tmp_path` escolhida pelo usuário geram eventos, e pastas fora da lista escolhida não são observadas — verificado por `tests/observe/test_files_collector.py` (F7-T05).
- **AC006:** do histórico do navegador de teste, só domínios do período observado são extraídos, sem caminho nem consulta — verificado por `tests/observe/test_browser_collector.py` (F7-T06), com banco sintético.
- **AC007:** o agregador encontra padrões em eventos sintéticos e o resumo não contém títulos de janela, caminhos completos nem URLs completas — verificado por `tests/observe/test_aggregate.py` (F7-T07).
- **AC008:** "o que dá para automatizar" envia ao `FakeEngine` apenas o resumo agregado, e o rascunho de automação nasce desativado — verificado por `tests/observe/test_suggest.py` (F7-T08).
- **AC009:** "apagar tudo" remove eventos, resumos e sessões, e só executa depois de confirmação na tela — verificado por `tests/observe/test_session.py` (F7-T02).
- **AC010:** nenhum teste padrão lê eventos reais do usuário nem observa pastas, janelas ou navegador reais — verificado por `uv run pytest`.

## Motores e ferramentas

- O mapeamento não é ferramenta de motor: não cria nem expõe ferramenta nova no registro (F3-T01). Coletar não depende de motor.
- Sugestões usam o roteador de motores (F3-T06) com o mesmo `FakeEngine` nos testes. Claude, Gemini e Gemma recebem exatamente o mesmo resumo.
- Funciona offline: observação, agregação e apagar tudo não precisam de API externa. Sem motor disponível, só as sugestões ficam indisponíveis.

## Segurança e privacidade

- **Consentimento:** a observação só começa quando o usuário pede, e para quando ele pede. Não há início automático, nem com o Jarbas aberto (constituição, regra 11).
- **Indicador:** a observação ligada aparece na tela o tempo todo.
- **Dados lidos:** nomes de processos, títulos de janelas, nomes e tipos de operação em arquivos das pastas escolhidas, domínios de navegação e o histórico do próprio Jarbas.
- **Dados que nunca são lidos:** teclas digitadas, conteúdo de telas, conteúdo de arquivos, conteúdo de páginas, senhas, cookies, consultas de busca e textos falados ou digitados no chat.
- **Onde fica:** eventos brutos só no SQLite do diretório de dados do usuário, fora do repositório (constituição, regra 9). Nada é enviado para fora do PC pelos coletores.
- **O que vai ao motor:** só o resumo agregado de F7-T07, sem títulos de janela, caminhos completos nem URLs completas (constituição, regra 11). Nunca eventos brutos.
- **Ações:** o mapeamento não age sobre arquivos, apps nem navegador. Apagar tudo e criar automação são as únicas ações e pedem confirmação na tela.
- **Testes:** usam só fontes simuladas, `tmp_path` e banco sintético (constituição, regras 9 e 10).

## Dados

- Tabela `observe_sessions`: id, início, fim (nulo enquanto ligada), fontes ativas.
- Tabela `observe_events`: id, sessão, tipo, fonte, horário, duração, detalhe restrito à fonte (JSON).
- Tabela `observe_summaries`: id, período, resumo agregado (JSON), gerado em. Pode ser apagada com o restante pelo botão "apagar tudo".
- Migração numerada e reversível (`up` e `down`) em F7-T02, dentro do PR. Nada é aplicado no banco real.

## Decisões de implementação desta spec

- Amostragem de apps e janelas: a cada 5 segundos, com evento apenas quando a janela ativa muda ou ao fim da sessão (escolha da spec, ajustável; não foi perguntada).
- Pastas observadas: escolhidas pelo usuário na tela de observação, uma a uma, e sempre dentro de `allowed_folders`.

## Questões em aberto

- **F7-T06:** como coletar a navegação? Opções: "histórico local do navegador escolhido, só do período observado, guardando só o domínio (recomendado: sem extensão, mínimo de dados)" ou "extensão própria no navegador (mais precisa, bem mais trabalho)". Também falta escolher o navegador (Edge, Chrome ou Firefox). Pergunta feita na tarefa, não nesta spec.
