# Primeira execução guiada: chave do Gemini

- **Tarefa do plano:** FU-T03
- **Status:** implementada

## Objetivo
Sem chave e com o Gemini como motor (agora o padrão), o chat mostra o cartão "Falta a chave do Gemini", com onde gerar a chave gratuita e o botão "Colocar a chave", que abre Configurações já no campo.

## Fora do escopo
- Validar a chave contra o Google; outros motores (ver FU-T17).

## Fluxo
1. O chat lê `/alfred/configuracoes`; com `motor_ativo=gemini` e sem chave (guardada ou do ambiente), mostra o cartão.
2. "Colocar a chave" navega para `/configuracoes-alfred#chave`; a tela foca o campo.
3. Salvo o valor, o cartão some na próxima abertura.

## Reuso do OpenJarvis
Nenhum.

## Dados
Nada novo. A chave segue guardada na tabela `settings` e nunca volta inteira. Nada vai ao motor.

## Confirmações na tela
Nenhuma (salvar a chave é ação local do usuário).

## Textos em pt-BR
`faltaChave` em `i18n/pt-BR/configuracoes-alfred.ts`.

## Critérios de aceite
- **CA-1:** cartão com título, link do AI Studio e botão (`CartaoFaltaChave.test.tsx`).
- **CA-2:** `precisaDeChaveGemini` correto nos quatro casos.
- **CA-3:** padrão de motor é Gemini (`tests/test_config.py`).
- **CA-4:** Playwright local: cartão aparece, botão abre Configurações com o campo da chave focado.

## Riscos
- Sem rede, o Gemini falha e o roteador usa o Foundry (se instalado).
