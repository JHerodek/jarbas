# Protocolo de dúvidas

Vale para qualquer sessão, skill ou agente deste projeto. As skills `/executar-plano` e `/validar-e-limpar` seguem este arquivo.

## 1. Quando perguntar

- Requisito ambíguo ou contraditório.
- Decisão técnica em aberto que muda arquitetura, dados ou interface.
- Necessidade de mexer fora do escopo da tarefa.
- Tarefa que toca segredo, dados reais do usuário (banco local, mapeamento de ações) ou o sistema do Windows.
- Item de limpeza cuja remoção não é segura.

O que dá para descobrir lendo o código, os testes, as specs ou o plano **não** vira pergunta.

## 2. Como perguntar

Sempre com a ferramenta `AskUserQuestion`, nunca em texto corrido no chat.

- Até 4 perguntas por chamada, um assunto por pergunta, com o ID da tarefa no texto (ex.: "F4-T01: qual biblioteca de fala→texto usar?").
- De 2 a 4 opções concretas, cada uma com descrição de uma linha que diga a consequência.
- A opção recomendada vem **primeiro**, com "(Recomendado)", e a descrição diz o porquê (evidência no código, padrão do projeto, menor risco).
- Não crie a opção "Outro": a ferramenta já oferece.

## 3. Depois da resposta

Registre a decisão na tabela "Decisões tomadas" de `docs/PLANO-DESENVOLVIMENTO.md` (data, ID da tarefa, pergunta, escolha) **no mesmo commit da tarefa**, para que nenhuma tarefa futura pergunte de novo. Depois continue a execução.

## 4. Sub-agentes

Sub-agentes não têm acesso a `AskUserQuestion`. Um sub-agente não decide sozinho: interrompe e devolve a dúvida já estruturada (pergunta, opções, recomendada e motivo). A sessão principal faz a pergunta e retoma a tarefa com a resposta.

## 5. Sem usuário disponível

Em CI ou execução sem interface: não chute. Marque a tarefa `BLOQUEADA: dúvida — <pergunta>` no plano e liste a pergunta, já com opções e recomendação, no relatório final.
