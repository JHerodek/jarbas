# Modo online e modo offline acelerado — spec

- **Tipo:** feature
- **Status:** aprovada
- **Tarefas no plano:** F9-T01 a F9-T13

> **Revisão (F9-T13, 2026-12-11):** o Ollama foi trocado pelo **Foundry Local** (decisão do usuário: a rede do notebook bloqueia o Ollama e o Hugging Face). Onde esta spec diz "Ollama", leia "servidor do Foundry Local em `localhost`". Opções exclusivas do Ollama (`keep_alive`, `num_ctx`) não se aplicam: o Foundry mantém o modelo carregado com `foundry model load`. O modelo padrão é o `qwen3-4b` (medido no notebook). Detalhes em `specs/features/foundry-local/spec.md`.

## Objetivo

Ter dois modos claros: **online**, com o Claude, e **offline**, com uma IA local pelo Ollama. O modo offline precisa ser rápido o bastante num notebook sem placa de vídeo dedicada (referência: Intel Core i5-1145G7, 4 núcleos, Iris Xe integrada, 16 GB de RAM), sem perder a lista fechada de ferramentas nem as confirmações.

## Escopo

- **Dentro:**
  - Interruptor "Usar o Claude" (F3-T09).
  - Gemini na ordem automática, depois do Claude (F9-T11).
  - Ferramentas equivalentes às nativas do Claude Code para os três motores, incluindo o terminal (F9-T12).
  - Motor local com qualquer modelo do Ollama (Qwen, Llama ou Gemma), escolhido por medição.
  - Comandos fixos também no texto digitado.
  - Otimizações do motor local.
  - Script de medição.
  - Cascata de modelo rápido e modelo principal.
  - Comparação com o llama.cpp, condicional.
- **Fora:**
  - Treinar ou ajustar modelos (fine-tuning).
  - Modelos fora do Ollama antes da comparação de F9-T10.
  - Acesso à Anthropic por rede bloqueada (só com liberação da TI).
  - Usar o `claude.ai` do navegador como motor, recusado por contornar o bloqueio da rede e os termos de uso.

## Histórias de usuário

- Como usuário, quero ligar o Claude quando estou numa rede que permite, e desligá-lo para trabalhar só com a IA local, que não manda dados para fora do PC.
- Como usuário, quero que pedidos simples digitados ("que horas são?", "abra o YouTube") respondam na hora, sem esperar a IA.
- Como usuário num notebook sem placa de vídeo, quero que a IA local comece a responder em poucos segundos.
- Como usuário, quero escolher o modelo local com números do meu PC, e não no escuro.

## Comportamento

### Modos

| Interruptor "Usar o Claude" | Modo automático | Seletor de motor |
|---|---|---|
| Ligado | Claude → Gemini → IA local | Automático, Claude, Gemini, IA local |
| Desligado | Gemini → IA local | Automático, Gemini, IA local |

- **Totalmente offline:** escolher "IA local" no seletor. Nada sai do PC.
- **O Gemini fica na ordem automática** (decisão F9-T01 revista pelo usuário em F9-T11): na rede de referência, ele é o único motor de IA que a rede libera. Precisa de chave e modelo nas Configurações.
- Os resumos de e-mail e Teams valem para os três motores (F9-T11).

### Pirâmide de resposta (do mais rápido ao mais lento)

1. **Comandos fixos:** a mesma tabela da voz (`voice/commands.py`) passa a valer para o texto digitado. Pedido reconhecido executa a ferramenta direto, sem motor; o resto segue para o motor. As confirmações continuam iguais.
2. **Modelo rápido** (opcional, `local_fast_model`): pedidos curtos que pedem ferramenta. Só existe se a medição (F9-T08) mostrar ganho.
3. **Modelo principal** (`local_model`): conversa, resumos e pedidos ambíguos. Se o rápido não souber escolher a ferramenta, o pedido sobe para o principal uma vez.

### Motor local

- **Nome na tela:** "IA local · <modelo>" (ex.: "IA local · qwen3:4b"). O identificador interno continua `gemma` em `engine` e no código, para não quebrar `config.toml` existentes.
- **Configuração:** `local_model` substitui `gemma_model`. Um `config.toml` antigo só com `gemma_model` continua valendo e é regravado com `local_model`. O padrão segue `gemma4:e4b` até a medição.
- **Otimizações:**
  - **Modelo carregado:** `keep_alive` configurável (`local_keep_alive_minutes`, padrão 30), para o modelo ficar na memória entre pedidos.
  - **Aquecimento:** ao abrir o app com o Claude desligado, uma chamada vazia em segundo plano carrega o modelo, sem bloquear a interface.
  - **Contexto explícito:** `local_context_tokens`, padrão 8192, enviado ao Ollama (`num_ctx`) para a persona e as ferramentas nunca serem cortadas.
  - **Histórico curto:** só as últimas `local_history_messages` mensagens (padrão 12) vão ao motor local. Todas continuam salvas no banco.
  - **Prefixo estável:** persona e ferramentas sempre no começo e na mesma ordem, sem data ou hora no prefixo, para o Ollama reaproveitar o que já processou entre pedidos.
  - **Ferramentas por assunto:** um filtro por palavras-chave escolhe os grupos de ferramentas do pedido (arquivos, widgets, navegador, e-mail, Teams, WhatsApp, teclado e mouse) e manda só esses. Sem assunto reconhecido, vão todos.
  - **Temperatura baixa** (0,2) nas rodadas com ferramentas.
  - **Nova tentativa:** argumento recusado pelo registro volta ao modelo com a mensagem de erro, uma vez.

### Medição

- O script `scripts/bench_local.py`, rodado à mão e nunca pelo pytest, manda ~30 pedidos típicos em pt-BR a cada modelo do Ollama informado. Ele mede:
  - acerto do nome da ferramenta esperada;
  - acerto dos argumentos principais;
  - tempo até o primeiro trecho;
  - tempo total.
- O script **não executa ferramentas**: só confere qual seria chamada. A saída é uma tabela no terminal e, opcionalmente, um CSV.

## Critérios de aceite

- **AC001:** com o Claude ligado, o automático segue Claude → Gemini → IA local; com o Claude desligado, Gemini → IA local, sem chamar o Claude — verificado por `tests/engines/test_router.py`.
- **AC002:** pedido digitado que bate na tabela de comandos fixos executa a ferramenta sem chamar o motor; pedido fora da tabela vai ao motor; ferramenta que exige confirmação continua pedindo — verificado por `tests/ui/test_text_commands.py`.
- **AC003:** o indicador mostra "IA local · <modelo>" (ex.: "IA local · qwen3-4b"); `local_model` é lido e gravado; um `config.toml` só com `gemma_model` continua funcionando — verificado por `tests/test_config.py` e `tests/ui/test_engine_indicator.py`.
- **AC004** (revisto em 2026-12-11 para o Foundry Local): o motor local envia ao servidor a temperatura 0,2, no máximo 400 tokens por rodada e só as últimas `local_history_messages` mensagens (padrão 12), depois do system prompt — verificado por `tests/engines/test_local.py` (cliente simulado).
- **AC005** (cumprido em F9-T13): com o motor "IA local" escolhido, abrir o app dispara um aquecimento do modelo local fora da thread da interface; falha no aquecimento não mostra erro nem bloqueia — verificado por `tests/test_app_wiring.py`. No modo automático não há aquecimento: o notebook tem pouca memória livre e o modelo ocupa cerca de 4 GB.
- **AC006:** o prefixo (persona e ferramentas) é idêntico entre dois pedidos seguidos com o mesmo assunto — verificado por `tests/engines/test_local.py`.
- **AC007:** o filtro por assunto manda só os grupos de ferramentas do pedido, e todos quando nenhum assunto é reconhecido — verificado por `tests/tools/test_tool_topics.py`.
- **AC008:** argumento recusado pelo registro volta ao modelo uma vez com a mensagem de erro; depois da segunda rodada com erro, a rodada seguinte vai sem ferramentas e a resposta explica o erro — verificado por `tests/engines/test_local.py`.
- **AC009:** o script de medição usa `LocalEngine.probe` (uma rodada, sem executar ferramenta), roda nos testes com resultados falsos e produz a tabela com acerto e tempos — verificado por `tests/scripts/test_bench_local.py` e `tests/engines/test_local.py`.
- **AC010:** com `local_fast_model` definido, pedidos curtos com ferramenta usam o modelo rápido; se ele não escolher ferramenta válida, o pedido sobe para o principal uma vez — verificado por `tests/engines/test_local.py`.
- **AC011:** medição real no Windows registrada em `docs/checklists/offline-windows.md` (modelos testados, acerto, tempos, modelo escolhido) — verificado por checagem manual.

## Motores e ferramentas

- Não cria ferramenta. Muda o roteador (ordem automática), o motor local e a entrada de texto (tabela de comandos).
- Funciona offline por completo no modo offline, exceto as ferramentas que dependem de rede por natureza (enviar e-mail, ligar, WhatsApp, Office online).
- Mesmas regras para todos os motores: o filtro por assunto só **reduz** o que o modelo vê. Não libera ferramenta nova, e as confirmações continuam no registro.

## Segurança

- O Ollama continua só em `localhost`. Endereço remoto é recusado, como hoje.
- O script de medição fala só com o Ollama local, usa pedidos sintéticos e não executa ferramentas, então não envia e-mail, não digita e não clica.
- Os comandos fixos no texto usam a mesma lista fechada da voz. Nada digitado chega a shell.
- Escolher o modelo local é decisão do usuário, com licença conferida: Qwen e Gemma costumam ser Apache 2.0; o Llama tem licença própria da Meta. Conferir a do tamanho escolhido antes de distribuir o `.exe`.

## Dados

Chaves novas no `config.toml`, todas com padrão:
- `local_model`, que substitui `gemma_model`, aceito na leitura;
- `local_fast_model`, vazio por padrão;
- `local_keep_alive_minutes`;
- `local_context_tokens`;
- `local_history_messages`.

Nenhuma tabela nova.

## Questões em aberto

- Qual modelo principal e se vale um modelo rápido: decidido em F9-T08 com os números da medição. Candidatos: Qwen, Llama e Gemma em tamanhos de 1 a 8 bilhões de parâmetros, com tags conferidas na biblioteca do Ollama na hora.
- Trocar o Ollama pelo llama.cpp com Vulkan (pode usar a Iris Xe): só se F9-T08 mostrar lentidão. Decidido em F9-T10.
