# Layout da janela principal — spec

- **Tipo:** feature
- **Status:** implementada
- **Tarefas no plano:** fora do plano (pedido direto do usuário)

## Objetivo

Dar ao Jarbas uma interface de aplicativo de desktop profissional, no padrão dos apps de chat com IA: navegação numa barra lateral, conversa ao centro e caixa de mensagem fixa embaixo.

## Escopo

- **Dentro:** barra lateral, histórico de conversas, cabeçalho de estado, mensagens com Markdown, caixa de mensagem, diálogos (configurações, observação, automações, confirmações), painel de widgets à direita, tema visual único e atalhos de teclado.
- **Fora:** tema claro, busca no histórico, renomear conversa, arrastar arquivos para o chat.

## Histórias de usuário

- Como usuário, quero achar todas as áreas do Jarbas na barra lateral para não procurar botões soltos.
- Como usuário, quero reabrir e apagar conversas antigas para continuar de onde parei.
- Como usuário, quero interromper uma resposta longa sem fechar o app.
- Como usuário, quero ler respostas formatadas (listas, negrito, código) e copiá-las com um clique.

## Comportamento

- **Barra lateral** (Ctrl+B recolhe): Nova conversa (Ctrl+N), Automações, Widgets (Ctrl+J), Observar (com ponto vermelho enquanto grava), Recentes (abrir; lixeira pede confirmação com o nome da conversa) e Configurações (Ctrl+,). Abaixo de 900 px de largura ela começa recolhida.
- **Cabeçalho:** título da conversa, indicador da observação (sempre visível enquanto ela grava) e o motor que respondeu por último.
- **Conversa:** o rosto fica grande na conversa vazia, com saudação e sugestões (a sugestão só preenche a caixa); depois fica compacto no topo. Mensagens do usuário em balão à direita; respostas do Jarbas em Markdown, com três pontos enquanto o primeiro trecho não chega e botão de copiar ao passar o mouse.
- **Caixa de mensagem:** Enter envia, Shift+Enter quebra a linha; escolha do motor (Automático, Claude, Gemini, Gemma local); microfone (segurar); Enviar vira Parar (Esc) durante a resposta. Avisos aparecem em faixas acima dela.
- **Diálogos:** título, subtítulo, corpo com rolagem e ações à direita; Esc fecha. Ações destrutivas usam botão vermelho com o verbo ("Apagar conversa").

## Critérios de aceite

- **AC001:** a primeira mensagem cria a conversa na lista, com o texto como título — verificado por `tests/ui/test_conversations.py::test_first_message_creates_conversation_in_the_list`.
- **AC002:** Nova conversa limpa a tela sem apagar o histórico, e reabrir a anterior mostra as mensagens dela — `test_new_conversation_clears_screen_and_keeps_history`.
- **AC003:** apagar a conversa aberta volta para uma conversa nova — `test_deleting_open_conversation_returns_to_new`.
- **AC004:** Parar mantém o trecho recebido, grava no histórico e mostra o aviso — `test_stop_keeps_partial_reply_and_shows_notice`.
- **AC005:** a barra lateral tem a navegação e lista as conversas guardadas — `test_sidebar_lists_conversations_and_has_navigation`.
- **AC006:** os testes de tela existentes (chat, voz, observação, automações, widgets, configurações) continuam passando — `uv run pytest tests/ui`.

## Motores e ferramentas

Não usa motor de IA nem cria ferramenta. Parar a resposta cancela a tarefa asyncio do envio; vale para os três motores.

## Segurança

A chave do Gemini continua sem voltar para a tela (só "há chave guardada"). Confirmações de Edit, Write e Bash continuam obrigatórias; fechar o diálogo pelo X vale como recusa. O histórico fica só no SQLite local.

## Dados

Sem migração: usa as tabelas `conversations` e `messages` da migração 0001. Apagar uma conversa remove as mensagens dela.

## Questões em aberto

- Tema claro — opções: seguir o tema do Windows (recomendada, porque respeita a escolha do sistema), escolha manual nas configurações.
