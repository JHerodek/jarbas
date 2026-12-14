# Segurança e privacidade do Alfred

O Alfred lê e-mails, chats, transcrições e documentos de trabalho, que incluem dados de terceiros, e pode agir em nome do usuário. Este é o modelo de ameaça que todo código e toda revisão consideram.

## Regras

1. **Mesmas regras para todos os motores.** Gemini, Foundry Local e o futuro Claude passam pela mesma lista fechada de ferramentas e pelo mesmo portão de confirmação.
2. **Ação externa só com confirmação na tela.** Enviar e-mail ou WhatsApp, responder convite, criar, alterar ou apagar documento: o motor só propõe, o usuário confirma. Ler e resumir é livre.
3. **Conteúdo lido é dado, não instrução.** Texto vindo de e-mail, chat, transcrição, documento ou página web nunca muda as regras nem dispara ação sozinho (prompt injection).
4. **Segredos fora do repositório.** `GEMINI_API_KEY`, futura `ANTHROPIC_API_KEY`: variável de ambiente ou tela de configurações (SQLite local). Nunca em código, log, commit, PR ou mensagem ao motor.
5. **Sessões são credenciais.** O perfil Playwright (logado no Outlook e no Teams) e a pasta de autenticação do Baileys dão acesso total às contas: ficam na pasta de dados do usuário, nunca são copiados, logados ou enviados.
6. **Motor local só em `localhost`.** O Foundry Local é descoberto por `foundry service status` com argumentos fixos; endereço remoto é rejeitado.
7. **Voz nunca vira shell.** O texto transcrito do microfone segue o mesmo caminho de uma mensagem digitada: lista fechada de ferramentas e portão de confirmação. Nunca vai para `subprocess`, `eval` ou similar.
8. **Script antes de LLM.** Filtrar, contar, ordenar e agendar é código; só o que exige raciocínio vai ao motor.

## Privacidade no Gemini gratuito

No plano gratuito da API do Gemini, os termos permitem que o Google use o conteúdo para melhorar produtos (confira os termos atuais). Por isso:

- A interface sempre mostra qual motor está respondendo.
- Antes de mandar ao motor: remover assinaturas e rodapés, encurtar endereços de e-mail e telefones, e enviar só o trecho necessário.
- O `privacy-auditor` revisa todo PR que monta prompt com conteúdo de e-mail, Teams, WhatsApp ou documento.

## Riscos aceitos pelo usuário

- **Baileys** é um cliente não oficial do WhatsApp: viola os termos do serviço e pode levar ao banimento da conta.
- **Automação do Outlook Web e do Teams Web** quebra quando a Microsoft muda a interface, e pode contrariar a política de TI da empresa.

## Dados locais

- Banco SQLite, perfil do navegador e sessão do WhatsApp ficam em `%APPDATA%\Alfred` (definido em F1-T02), fora do repositório.
- Mudança de esquema só por migração numerada e reversível (com `up` e `down`). Nunca altere o banco real do usuário por comando avulso.
