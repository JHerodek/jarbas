---
name: nova-integracao
description: Roteiro para criar uma integração nova do Alfred (conector de dados, canal de mensagens ou motor de IA) no padrão de registros do OpenJarvis. Use quando o usuário pedir para integrar uma nova fonte, app ou motor.
argument-hint: "<nome-da-integração>"
---

Crie a integração `$ARGUMENTS`.

1. **Classifique.** Pergunte pela caixa de perguntas se não for óbvio:
   - conector (lê dados: e-mail, agenda, documentos) → `ConnectorRegistry`, base `openjarvis.connectors._stubs.BaseConnector`;
   - canal (conversa em mão dupla: WhatsApp) → `ChannelRegistry`, base `openjarvis.channels._stubs.BaseChannel`;
   - motor de IA → `EngineRegistry`; se a API for compatível com OpenAI, use a mesma base de `openjarvis/engine/openai_compat_engines.py`.
2. **Procure reuso.** Leia um exemplo parecido no OpenJarvis (ex.: `connectors/gmail.py`, `channels/whatsapp_baileys.py`, `connectors/granola.py`) e copie o formato (registro, `sync`, `ToolSpec`), não o código.
3. **Spec.** Se não houver spec em `specs/`, rode o fluxo de `/nova-spec` antes.
4. **Implemente em `src/alfred/connectors/`, `src/alfred/channels/` ou `src/alfred/engines/`**, registrando no ponto único de registro do Alfred.
   - Chamadas de rede ou navegador isoladas em funções pequenas, fáceis de simular.
   - Credenciais e sessões na pasta de dados do Alfred (`.claude/rules/security.md`).
   - Toda ação que envia ou altera algo passa pelo portão de confirmação.
5. **Teste** conforme `.claude/rules/testing.md`: fixtures sintéticas, sem serviço real.
6. **Configuração:** a integração começa **desligada** e aparece na tela de configurações em pt-BR.
7. Verifique (ruff, mypy, pytest) e peça `/review` antes do PR.
