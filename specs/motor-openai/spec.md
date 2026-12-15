# Motor OpenAI (ChatGPT) por chave de API

- **Tarefa do plano:** FU-T17
- **Status:** login com a conta do ChatGPT implementado (aprovada pelo usuário em 15/12/2026); modo chave de API implementado (15/12/2026)

## Objetivo

O usuário pode escolher a OpenAI como motor de IA, com a mesma lista fechada de ferramentas, o mesmo portão de confirmação e a mesma proteção de segredos do Gemini. O pedido original era "entrar com a conta do ChatGPT"; a documentação oficial descreve esse fluxo (em preview), e a spec o inclui junto com a chave de API.

## O que a pesquisa nas fontes oficiais confirmou (15/12/2026)

- A API e o ChatGPT têm cobrança separada. "ChatGPT and the API platform have separate billing systems" e "API usage is billed separately from your ChatGPT subscription". Fonte: https://help.openai.com/en/articles/9039756-billing-settings-in-chatgpt-vs-platform
- O "sign in with ChatGPT" aparece nas páginas oficiais para os clientes da própria OpenAI (Codex: app do ChatGPT, CLI, extensão de IDE e web), e a mesma página diz que sessões com chave de API são cobradas à parte. Fonte: https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan

## Login com a conta do ChatGPT: existe fluxo oficial (lido em 15/12/2026)

A documentação oficial descreve "Sign in with ChatGPT" com **uso do plano do ChatGPT** ("ChatGPT plan usage") para apps de código aberto e hospedados localmente. É um recurso em **preview**. Fontes: https://developers.openai.com/siwc/token-sharing-open-source (visão geral), `.../sign-in`, `.../models-and-inference`, `.../preview-limitations`, `.../token-reference` e `.../errors-and-recovery`.

O que a documentação diz, e que esta spec adota:

- OAuth 2 com PKCE (S256) e callback em `http://127.0.0.1:<porta>/auth/callback`, abrindo o navegador do sistema em `https://auth.openai.com/api/accounts/authorize`. Sem segredo de cliente. Escopos: `openid profile email offline_access resource.invoke chatgpt.tokens.use.direct`; `resource=https://api.openai.com/v1`.
- Primeiro registro com `client_id=dynamic_agent_client`, `agent_name_hint` (nome do app) e `ext_agent_host_id` (identificador estável do computador, `urn:uuid:...`, gerado uma vez e guardado). O callback devolve o `client_id` emitido, que deve ser guardado e reusado.
- Troca do código em `https://auth.openai.com/api/accounts/oauth/token`; validar `state`, `nonce`, assinatura do ID token (JWKS da OpenAI), emissor, audiência e expiração; conferir que o escopo `chatgpt.tokens.use.direct` foi concedido.
- Inferência: `POST https://api.openai.com/v1/responses` com `Authorization: Bearer <access_token>`, `store: false` e `stream: true`; modelos listados por `GET https://api.openai.com/v1/models` com o mesmo token. Vários campos são recusados (`temperature`, `max_output_tokens`, `previous_response_id` por HTTP, ferramentas hospedadas etc.); o histórico vai inteiro em `input`.
- O acesso **não** dá acesso às conversas do ChatGPT. O uso é descontado do plano do usuário.
- O token precisa ser renovado pelo app (refresh rotativo) e guardado em arquivo protegido.
- Para app **pago ou hospedado remotamente** há um formulário de interesse à parte; o Alfred é local e de código aberto, e o caso se encaixa no que a página descreve, mas isso é uma leitura minha, não uma confirmação da OpenAI.

O que continua **não confirmado:** a estabilidade do preview (pode mudar ou sair), os limites de uso do plano, e o nome do modelo padrão (a documentação usa exemplos como `gpt-6.1-sol` que variam entre páginas; o app deve listar os modelos da conta em vez de fixar um). [PREENCHER] modelo padrão e limites ao testar com uma conta real.

## Dois modos de entrar

1. **Conta do ChatGPT (preview):** fluxo acima; sem chave, usa o plano do usuário.
2. **Chave de API:** cobrada à parte da assinatura; para quem não quer o preview.

Os dois usam o mesmo motor "OpenAI" e o mesmo cliente da API Responses; só muda de onde vem o token.

## Fora do escopo

- Uso hospedado/remoto, apps pagos e o formulário de interesse da OpenAI.
- Ferramentas hospedadas da Responses API (busca em arquivos, interpretador de código, MCP hospedado): só ferramentas do registro do Alfred, como nos outros motores.
- Cobrança, saldo ou limite de gasto da API dentro do Alfred.
- Ligar o motor sozinho: nasce desligado.

## Fluxo

0. **Entrar com o ChatGPT:** o botão abre o navegador do sistema, o usuário autoriza, o callback em `127.0.0.1` devolve o código, o Alfred troca por token, valida o ID token, guarda as credenciais (SQLite local, tabela `settings`, nunca em log) e mostra o e-mail da conta. "Sair" apaga as credenciais.
1. Em Configurações, o usuário vê o motor "OpenAI" desligado, com o aviso de que a API é cobrada à parte da assinatura do ChatGPT.
2. Ele digita a chave da API (campo mascarado); a tela guarda no SQLite local, igual à chave do Gemini, e mostra só os 4 últimos caracteres.
3. Ele escolhe "OpenAI" como motor ativo ou como reserva. O chip do cabeçalho mostra o motor e o modelo em uso.
4. Sem chave, o chat mostra o cartão "Falta a chave da OpenAI" com o botão que leva às Configurações (mesmo padrão do Gemini).

## Reuso do OpenJarvis

O modo chave de API **não** usa o `CloudEngine`/preset do OpenJarvis (decisão na implementação): reaproveita o `ChatGPTEngine` (API Responses), só trocando o provedor do token pela chave (`src/alfred/openai_chave.py`). Assim há um único caminho de conversão e as mesmas proteções (`store: false`, lista fechada de ferramentas). Roteador, ferramentas e portão de confirmação não mudam. Motor ativo: `openai`.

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

- **CA-1:** o motor `chatgpt` converte mensagens e ferramentas para a API Responses com `store: false`, `stream: true` e sem os campos recusados; lê texto, uso e chamadas de ferramenta do fluxo (`tests/engines/test_chatgpt.py`).
- **CA-2:** a tela só recebe estado, e-mail e modelo; credenciais ficam só no SQLite local e nenhuma rota as devolve (`tests/engines/test_chatgpt_login.py::test_rotas_nunca_devolvem_token`).
- **CA-3:** o motor ChatGPT usa os mesmos esquemas do registro de ferramentas que o Gemini; o chat não muda (`esquemas_para_motor`).
- **CA-4:** nenhum teste chama a API real nem abre navegador; OAuth, token e Responses são falsos (`httpx.MockTransport`), e o callback é um pedido real ao loopback.
- **CA-5:** a tela mostra o aviso de preview e de uso descontado do plano, e fica desligada por padrão (`npm --prefix frontend test`).
- **CA-6:** o fluxo gera `state`, `nonce` e PKCE novos por tentativa, rejeita `state` diferente e `client_id` trocado, e recusa token sem o escopo `chatgpt.tokens.use.direct`, ID token com assinatura, emissor, audiência, validade ou nonce errados (`tests/engines/test_chatgpt_auth.py`).
- **CA-7:** o token é renovado antes de vencer e depois de um 401; access, refresh, escopos e validade são trocados juntos; só refresh inutilizável apaga o login, falha de rede não.
- **CA-8:** token, refresh token e ID token não aparecem em `repr`, mensagem de erro nem resposta de rota (testes acima).
- **CA-9:** a chave (`OPENAI_API_KEY` ou digitada) vai só como `Bearer` ao `api.openai.com`; as rotas devolvem só os 4 últimos caracteres; chave recusada (401) não é reenviada e mostra "A OpenAI recusou a chave..."; a lista de modelos traz só os de conversa (`tests/engines/test_openai_chave.py`, `ChaveOpenAI.test.tsx`).

## Não implementado ainda

- Verificação com conta real: o formato das ferramentas na API Responses (campo `tools` de nível superior versus agrupadas em namespaces, como a página de limitações do preview sugere) não foi comprovado contra o servidor da OpenAI.

## Segurança

- Mesmas regras de todos os motores (`.claude/rules/security.md`): lista fechada, escopo de pastas, confirmação para ação externa, voz nunca vira shell.
- A interface mostra qual motor está ativo; o conteúdo vai a um serviço externo pago, e isso aparece no aviso.
- Conteúdo lido por ferramentas continua sendo dado, não instrução.

## Riscos

- O login com a conta é um **preview**: a OpenAI pode mudar o fluxo, os limites ou retirá-lo. O Alfred mantém a chave de API como alternativa.
- Guardar refresh token no SQLite local amplia o dano se o arquivo vazar; o arquivo fica fora do repositório e as rotas nunca devolvem o token.
- Não dá para testar com a conta real nesta sessão; só com servidores falsos. A primeira prova real é do usuário.
- Custo por token na API é do usuário; o cache de respostas repetidas e "script antes de LLM" seguem valendo.
