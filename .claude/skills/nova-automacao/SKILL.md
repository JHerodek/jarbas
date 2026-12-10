---
name: nova-automacao
description: Cria uma nova automação recorrente do Jarbas (ação + agendamento) no módulo de automações. Use quando o usuário pedir para automatizar uma tarefa repetida ou transformar uma sugestão do mapeamento de ações em automação.
disable-model-invocation: true
argument-hint: "<descrição da tarefa a automatizar>"
---

Crie a automação descrita em `$ARGUMENTS`.

0. **Pré-requisito:** o módulo de automações (`src/jarbas/automations/`, fase F6 do plano) precisa existir. Se não existir, pare e diga ao usuário que esta skill depende das tarefas F6 do plano.
1. **Entenda a tarefa.** Pergunte pela caixa de perguntas (`.claude/rules/asking-questions.md`) só o que faltar: entradas (pastas, arquivos), saída esperada, regras de negócio, frequência e horário, e o que fazer se o computador estiver desligado no horário.
2. **Script antes de LLM.** Implemente como código Python determinístico tudo que não exigir raciocínio. Use o motor só no passo que precisar, pela interface de `src/jarbas/engines/`, para funcionar também com o motor reserva.
3. **Regras fixas no código.** As regras de negócio que o usuário explicar entram na definição da automação (não em memória de conversa), para que a próxima execução não precise de explicação de novo.
4. **Segredos** (senha de app, chaves) só por variável de ambiente; documente o nome da variável na automação. Nunca peça para o usuário colar senha no chat.
5. **Agendamento** pelo agendador interno do Jarbas. Não use `schtasks`, `Register-ScheduledTask` nem registro do Windows: são bloqueados neste projeto.
6. **Teste** com dados sintéticos em `tmp_path` e rode `uv run pytest`.
7. **Primeira execução assistida:** mostre ao usuário o resultado de uma execução de teste e pergunte se confere antes de ativar o agendamento.
8. Entregue em branch `feat/automation-<slug>` com PR para `main`, como em `/fix-issue`.
