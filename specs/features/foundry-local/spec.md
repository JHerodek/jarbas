# Spec: motor local pelo Foundry Local

Tarefa: F9-T13. Decisões do usuário (2026-12-11): o Foundry Local substitui o Ollama; o modelo padrão é o `qwen3-4b`; o motor local vem antes da voz.

## Por quê

No notebook de referência (i5-1145G7, Iris Xe, 16 GB, rede corporativa), o Ollama e o Hugging Face são bloqueados. O Foundry Local (Microsoft, instalado por `winget install Microsoft.FoundryLocal`) baixa os modelos e roda na Iris Xe. Medições feitas pelo usuário com o `qwen3-4b-generic-gpu:2`, servidor local e modelo carregado, Chrome aberto:

| Pedido | Tempo |
|---|---|
| 25 tokens de entrada, 14 de saída, `/no_think` | 2,2–2,4 s |
| 3 ferramentas (648 tokens de entrada), chamada `search_text` correta | 9,1 s |
| Raciocínio ligado (300 tokens só pensando) | 37–39 s, sem resposta |

Cerca de 8 tokens/s gerando e 170 tokens/s lendo. Chamada de ferramenta nativa no formato OpenAI (`tool_calls`). Os argumentos só vieram certos com descrição e exemplo em cada parâmetro.

## Comportamento

- O motor local (id interno `gemma`, rótulo "IA local") fala com o servidor do Foundry Local pela API compatível com a OpenAI (`/v1/chat/completions`), sem streaming, por `httpx`. O pacote `ollama` sai do projeto.
- **Endereço:** `local_url` vazio (padrão) faz o Jarbas descobrir o endereço pela saída de `foundry status`. Só aceita `http://127.0.0.1:<porta>` ou `http://localhost:<porta>`; endereço remoto é recusado na configuração e na descoberta.
- **Modelo:** `local_model` (padrão `qwen3-4b`). Antes da primeira resposta, o Jarbas roda `foundry model load <modelo>` e lê o nome completo da variante na saída (ex.: `qwen3-4b-generic-gpu:2`), que é o nome aceito pelo servidor.
- Os comandos do Foundry são fixos (`status`, `model load`), sem texto do usuário, com tempo limite e sem janela de console.
- **Raciocínio desligado** nos modelos Qwen3: o Jarbas acrescenta `/no_think` à última mensagem do usuário. `reasoning_content` e blocos `<think>` nunca aparecem na resposta.
- Temperatura 0,2, no máximo 400 tokens por rodada (F9-T15), até 10 rodadas de ferramenta, como o motor anterior.
- Servidor fora do ar: aviso "Foundry Local fora do ar" e o endereço descoberto é esquecido (a porta pode mudar). Foundry não instalado ou modelo não baixado: aviso com o comando que resolve.
- O motor local recebe as mesmas ferramentas do registro que o Claude e o Gemini.
- Configuração antiga: `gemma_model` e `ollama_url` continuam aceitos no `config.toml` e são ignorados.

## Critérios de aceite

- AC001: o pedido leva modelo, mensagens com o sistema primeiro, ferramentas do registro no formato OpenAI e temperatura 0,2.
- AC002: uma resposta com `tool_calls` executa a ferramenta pelo registro e devolve o resultado com `role: tool` e o `tool_call_id`; a rodada seguinte responde em texto.
- AC003: com modelo Qwen3, a última mensagem do usuário termina em `/no_think`; o texto devolvido não contém `<think>` nem o raciocínio.
- AC004: com `local_url` vazio, o endereço vem da saída de `foundry status`; um endereço que não seja local é ignorado.
- AC005: o nome da variante vem da saída de `foundry model load`; sem nome na saída, usa o próprio `local_model`.
- AC006: servidor fora do ar levanta `EngineUnavailable` e a próxima chamada descobre o endereço de novo; Foundry ausente ou modelo não baixado levanta `EngineUnavailable` com o comando que resolve.
- AC007: `local_url` remoto é recusado na configuração; `gemma_model` e `ollama_url` antigos não quebram a leitura.
- AC009: o resultado de cada ferramenta volta com `name` (sem ele o modelo se confundiu no teste do usuário) e, nos modelos Qwen3, termina em `/no_think` (o resultado abre um turno novo, e o raciocínio voltava).
- AC010: uma chamada repetida com os mesmos argumentos não roda de novo; o Jarbas responde ao modelo que ela já foi feita e pede a resposta final numa rodada sem ferramentas (medido: o `qwen3-4b` repetiu `search_text` até o limite de 10 rodadas).
- AC011: resposta final vazia vira o aviso "a IA local não conseguiu responder", nunca uma bolha vazia.
- AC012 (F9-T15): se todas as ferramentas de uma rodada deram certo, a rodada seguinte vai sem ferramentas e com o pedido de resposta final; com erro, o modelo ainda pode tentar outra chamada. Medido: depois de achar o arquivo, o `qwen3-4b` chamou `open_app("notas")` sem ninguém pedir e depois gastou 135 s pensando.
- AC013 (F9-T15): no máximo 400 tokens por rodada (pior caso de ~50 s a 8 tokens/s, em vez de 135 s).
- AC008: a interface mostra "IA local" no indicador, no seletor e nas Configurações ("Modelo da IA local", apelido do Foundry).

## Fora do escopo

Streaming, ferramentas por assunto (F9-T06), nova tentativa (F9-T07), voz pelo Whisper do Foundry e medição automatizada (F9-T02). Testes nunca chamam o Foundry real.
