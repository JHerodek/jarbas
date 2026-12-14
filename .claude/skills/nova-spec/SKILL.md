---
name: nova-spec
description: Cria a spec.md de uma nova feature, integração ou automação do Alfred a partir do template, com critérios de aceite numerados. Use quando o usuário pedir para especificar ou escrever a spec de uma funcionalidade antes de implementá-la.
argument-hint: "<nome-da-feature>"
---

Crie a spec de `$ARGUMENTS`.

1. Leia `specs/TEMPLATE.md`, `CLAUDE.md` e `.claude/rules/security.md`.
2. Procure no plano (`docs/PLANO-DESENVOLVIMENTO.md`) a tarefa relacionada e use o ID dela.
3. Verifique no código do OpenJarvis (pacote `openjarvis` instalado pelo uv) se algo pronto cobre parte da feature e cite na seção "Reuso".
4. Pergunte pela caixa de perguntas (`.claude/rules/asking-questions.md`) só o que não está no plano nem no código: comportamento ambíguo, o que precisa de confirmação na tela, o que vai ao motor.
5. Escreva `specs/<slug>/spec.md` seguindo o template. Critérios de aceite numerados (CA-1, CA-2…), cada um verificável por teste que rode no contêiner Linux.
6. Mostre a spec e pergunte se pode salvar. Não escreva código de implementação.
