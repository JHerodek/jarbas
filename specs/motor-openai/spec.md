# Motor OpenAI (ChatGPT) por chave de API

- **Tarefa do plano:** FU-T17
- **Status:** rascunho

## Objetivo

O usuário pode escolher a OpenAI como motor de IA, com a mesma lista fechada de ferramentas, o mesmo portão de confirmação e a mesma proteção de segredos do Gemini. O pedido original era "entrar com a conta do ChatGPT"; esta spec separa o que a pesquisa confirmou do que não confirmou.

## O que a pesquisa nas fontes oficiais confirmou (15/12/2026)

- A API e o ChatGPT têm cobrança separada. "ChatGPT and the API platform have separate billing systems" e "API usage is billed separately from your ChatGPT subscription". Fonte: https://help.openai.com/en/articles/9039756-billing-settings-in-chatgpt-vs-platform
- O "sign in with ChatGPT" aparece nas páginas oficiais para os clientes da própria OpenAI (Codex: app do ChatGPT, CLI, extensão de IDE e web), e a mesma página diz que sessões com chave de API são cobradas à parte. Fonte: https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan

## O que NÃO foi confirmado

- Se existe fluxo oficial e suportado para um **aplicativo de terceiros** (como o Alfred) usar a assinatura do ChatGPT como motor. As páginas lidas não dizem isso. A documentação de desenvolvedores (`developers.openai.com`, para onde `platform.openai.com/docs` redireciona) não foi lida: o host está fora da rede desta sessão. Enquanto isso ficar sem resposta, **não há login com a conta do ChatGPT**: nada de automação de navegador, de extração de sessão ou de uso de credenciais de outro cliente. [PREENCHER] quando a documentação oficial for lida.
- O endpoint exato, o nome dos modelos e o formato do cabeçalho de autenticação. O motor de nuvem do OpenJarvis (`CloudEngine`) já escolhe o provedor pelo nome do modelo e é o ponto de reuso; o nome do modelo padrão fica [PREENCHER] até conferir a lista oficial.

## Fora do escopo

- Login com a conta/assinatura do ChatGPT (ver acima).
- Cobrança, saldo ou limite de gasto da API dentro do Alfred.
- Ligar o motor sozinho: nasce desligado.

## Fluxo

1. Em Configurações, o usuário vê o motor "OpenAI" desligado, com o aviso de que a API é cobrada à parte da assinatura do ChatGPT.
2. Ele digita a chave da API (campo mascarado); a tela guarda no SQLite local, igual à chave do Gemini, e mostra só os 4 últimos caracteres.
3. Ele escolhe "OpenAI" como motor ativo ou como reserva. O chip do cabeçalho mostra o motor e o modelo em uso.
4. Sem chave, o chat mostra o cartão "Falta a chave da OpenAI" com o botão que leva às Configurações (mesmo padrão do Gemini).

## Reuso do OpenJarvis

`openjarvis.engine.cloud.CloudEngine`, como o preset `gemini` em `src/alfred/engines/presets.py`: novo `Preset("openai", <modelo [PREENCHER]>, "OPENAI_API_KEY")`. Roteador, ferramentas e portão de confirmação não mudam.

## Dados

- A chave vem de `OPENAI_API_KEY` (ambiente) ou da tela (tabela `settings` do SQLite local). Nunca em código, log, commit, PR nem mensagem ao motor.
- **O que vai ao motor:** o mesmo que vai ao Gemini (pergunta, resultado das ferramentas e resumos já reduzidos). Nada de dados do mapeamento de ações além do resumo agregado.
- Sem migração nova se a chave couber na tabela `settings` existente.

## Confirmações na tela

Nenhuma nova. As ações externas continuam passando pelo portão (`tools/confirm.py`), com as mesmas regras de todos os motores.

## Textos em pt-BR

- "OpenAI (API paga, cobrada à parte da assinatura do ChatGPT)"
- "Falta a chave da OpenAI"
- "Colocar a chave"
- Erro de chave recusada: "A OpenAI recusou a chave. Confira se ela está ativa e se a conta tem saldo."

## Critérios de aceite

- **CA-1:** `presets.resolver("openai")` sem chave levanta `ErroChaveAusente` com a mensagem em pt-BR; com a chave no ambiente, devolve o motor sem expor a chave (`tests/engines/test_presets.py`).
- **CA-2:** a chave digitada na tela é guardada só no SQLite e a rota devolve apenas os 4 últimos caracteres (`tests/test_configuracoes.py`).
- **CA-3:** os três motores (Claude, Gemini, OpenAI) usam o mesmo registro de ferramentas; teste que compara a lista exposta a cada motor.
- **CA-4:** nenhum teste chama a API real; todos usam motor falso.
- **CA-5:** a tela mostra o aviso de cobrança separada e o estado desligado por padrão (`npm --prefix frontend test`).

## Segurança

- Mesmas regras de todos os motores (`.claude/rules/security.md`): lista fechada, escopo de pastas, confirmação para ação externa, voz nunca vira shell.
- A interface mostra qual motor está ativo; o conteúdo vai a um serviço externo pago, e isso aparece no aviso.
- Conteúdo lido por ferramentas continua sendo dado, não instrução.

## Riscos

- A suposição de que existe login de terceiros com a assinatura não foi confirmada; se for implementada sem fonte oficial, pode violar os termos da OpenAI.
- Custo por token na API é do usuário; o cache de respostas repetidas e "script antes de LLM" seguem valendo.
