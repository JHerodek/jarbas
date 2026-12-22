# Especificação funcional do Alfred: modelo

## 1. Identificação
Projeto, versão, data, autor, aprovador, status (Rascunho, Em revisão, Aprovada).

## 2. Objetivo e contexto
Problema, quem usa (o usuário dono do Alfred, em Windows), resultado esperado.

## 3. Escopo
O que está dentro e o que está explicitamente fora.

## 4. Atores e perfis de acesso
Usuário, motores de IA (Gemini, Foundry Local), conectores (Outlook Web, Teams Web, WhatsApp, OneDrive).

## 5. Glossário

## 6. Requisitos funcionais `RF-01`…
Para cada um: descrição; prioridade (P0, P1, P2); regras ligadas; critério de aceite em Dado/Quando/Então; status (novo, existente, alterado).

## 7. Regras de negócio `RN-01`…

## 8. Fluxos `FL-01`…
Fluxo principal e alternativos, passo a passo, com erros e exceções.

## 9. Requisitos não funcionais `RNF-01`…
Desempenho (com números), segurança, privacidade (conteúdo de e-mail, chat e WhatsApp nunca sai além do necessário ao motor), disponibilidade, acessibilidade, compatibilidade (Windows).

## 10. Dados
Entidades do SQLite do Alfred, atributos principais, retenção e descarte.

## 11. Integrações externas
Sistema, direção, formato, autenticação e o que acontece se falhar.

## 12. Telas e relatórios
Lista, campos e validações (a interface segue `docs/design/LAYOUT.md`).

## 13. Requisitos de produção `RP-01`…
Onde roda (instalador Windows publicado por tag), verificação de cada versão, backup dos dados do usuário e critérios para publicar.

## 14. Premissas, restrições e riscos

## 15. Questões em aberto `EF-Qnn`
Pergunta, opções, recomendada, dono e prazo.

## 16. Rastreabilidade
Requisito → fase/subfase → tarefas. Preenchida junto com o plano.

## 17. Controle de mudanças e aprovação
Versão, data, o que mudou, motivo, impacto e quem aprovou.

## 18. Auditoria da especificação
Por rodada (`E1`, `E2`…): achados de cada auditor, o que foi confirmado, descartado (com motivo) e resolvido, e se a auditoria convergiu.
