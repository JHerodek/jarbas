# Ligar e desligar o Claude — spec

- **Tipo:** feature
- **Status:** implementada
- **Tarefas no plano:** F3-T09

## Objetivo

Deixar o Claude configurado, mas sem rodar, quando ele não pode ser usado (por exemplo, numa rede que bloqueia `api.anthropic.com`). O Jarbas segue com o Gemini e o Gemma local, sem tentar o Claude a cada pedido.

## Escopo

- **Dentro:** chave `claude_enabled` no `config.toml`; interruptor "Usar o Claude" nas Configurações; roteador que pula o Claude quando ele está desligado; seletor de motor sem a opção Claude enquanto ele está desligado.
- **Fora:** desligar o Gemini ou o Gemma (o Gemini já fica desligado sem chave; a IA local, sem o Foundry Local); apagar o login do Claude; mudar a ordem do modo automático.

## Histórias de usuário

- Como usuário numa rede que bloqueia a Anthropic, quero desligar o Claude para o Jarbas responder pelo Gemini ou pelo Gemma sem erro nem espera.
- Como usuário, quero religar o Claude depois, sem refazer login nem configuração.

## Comportamento

- **Configurações → Motores de IA:** interruptor "Usar o Claude", ligado por padrão. A mudança vale na hora e fica guardada no `config.toml` (`claude_enabled`).
- **Claude desligado:**
  - O modo automático segue Gemini → Gemma. O Claude nunca é chamado, então nenhuma conexão com a Anthropic é aberta.
  - O seletor de motor mostra só Automático, Gemini e Gemma local.
  - Se o modo era `claude`, ele passa para `auto`, e a escolha é gravada.
  - O indicador mostra o primeiro motor da ordem (Gemini; ou Gemma, se o Gemini não estiver configurado) e não exibe o aviso de troca quando quem responde é esse primeiro motor.
  - Se o `config.toml` tiver `engine = "claude"` com `claude_enabled = false` (edição manual), o modo vira `auto` ao abrir o app.
- **Claude religado:** volta a ser o primeiro do modo automático e reaparece no seletor. O modo escolhido não muda.

## Critérios de aceite

- **AC001:** `claude_enabled` tem padrão `true`, é lido e gravado no `config.toml` e um valor que não seja verdadeiro ou falso é recusado — verificado por `tests/test_config.py`.
- **AC002:** com o Claude desligado, o modo `auto` responde pelo Gemini sem chamar o Claude e, com o Gemini indisponível, pelo Gemma; com tudo indisponível, a mensagem não cita o Claude — verificado por `tests/engines/test_router.py`.
- **AC003:** com o Claude desligado, o modo `claude` não chama o Claude e devolve a mensagem "O Claude está desligado nas Configurações." — verificado por `tests/engines/test_router.py`.
- **AC004:** desligar o Claude pela tela tira `claude` das opções do seletor, troca o modo `claude` por `auto`, grava as duas escolhas e mostra o primeiro motor no indicador sem aviso de troca; religar devolve a opção — verificado por `tests/ui/test_claude_toggle.py`.
- **AC005:** com `claude_enabled = false` e `engine = "claude"` no `config.toml`, o roteador montado pelo app abre em `auto`, com o Gemini como primeiro motor — verificado por `tests/test_app_wiring.py`.

## Motores e ferramentas

Não cria ferramenta nem muda o registro. Muda só quais motores o roteador consulta. Com o Claude desligado, os resumos de e-mail e Teams continuam recusados pelo Gemini (regra da spec de controle do PC) e funcionam pelo Gemma.

## Segurança

- Desligar o Claude não apaga credenciais nem o login do Claude Code; só deixa de chamá-lo.
- Com o Claude desligado e o Gemini ativo, os pedidos vão ao Google (plano gratuito). O indicador de motor mostra isso, como já acontece na troca automática.

## Dados

Nova chave `claude_enabled` (booleano, padrão `true`) no `config.toml`. Nenhuma tabela nova.

## Questões em aberto

Nenhuma.
