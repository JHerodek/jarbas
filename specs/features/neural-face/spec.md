# Rosto em rede neural — spec

- **Tipo:** feature
- **Status:** rascunho
- **Tarefas no plano:** F2-T01, F2-T02, F2-T03, F2-T04, F2-T05

## Objetivo

Dar ao Jarbas um rosto visível e vivo: nós e conexões luminosos que formam olhos, boca e contorno, mostrando se o Jarbas está ocioso, pensando ou falando. Assim o usuário sabe o estado do assistente sem ler a tela.

## Escopo

- **Dentro:** aparência do rosto; estados `idle`, `thinking` e `speaking`; abertura da boca seguindo a amplitude da fala (0 a 1); modo leve para computadores intermediários; reação aos eventos do chat.
- **Fora:** voz (captura e síntese), motores de IA, expressões faciais além dos três estados, personalização de cores pelo usuário, emoções inferidas do texto.

## Histórias de usuário

- Como usuário, quero ver o rosto parado e pulsando quando o Jarbas aguarda, para saber que ele está disponível.
- Como usuário, quero ver ondas nas conexões enquanto o Jarbas pensa, para saber que a resposta está a caminho.
- Como usuário, quero ver a boca abrir e fechar conforme a fala, para acompanhar a resposta falada.
- Como usuário em computador mais fraco, quero um modo leve que reduza o rosto, para o chat continuar fluido.

## Comportamento

### Aparência

- O rosto é um grafo de **nós** (pontos luminosos) ligados por **conexões** (linhas de brilho suave).
- O rosto é uma **malha triangulada de uma cabeça** (referência visual fornecida pelo usuário): silhueta com orelhas, sobrancelhas duplas, olhos com íris e pupila, nariz e lábios. Esses **pontos-guia** são desenhados à mão e definem a forma; os demais nós preenchem o interior numa grade hexagonal levemente deslocada, longe dos traços, e as conexões vêm de uma triangulação de Delaunay mais as linhas dos próprios traços.
- A geração é determinística: a mesma configuração sempre produz a mesma disposição de nós.
- Cores em tons de azul-ciano sobre fundo escuro. Brilho é desenhado no shader, não com sombras de Qt.

### Estados

| Estado | Comportamento visual |
|---|---|
| `idle` | Pulso lento e suave de brilho em todos os nós. Boca fechada. |
| `thinking` | Ondas de brilho percorrem as conexões de forma contínua. Boca fechada. |
| `speaking` | Nós da boca se afastam verticalmente conforme a amplitude; o resto segue o pulso de `idle`. |

- A transição entre estados dura 300 ms e não corta bruscamente.
- Estado desconhecido não é aceito: o componente mantém o último estado válido e registra o erro sem travar.

### Amplitude da fala

- Entrada: valor real entre 0 e 1, recebido de quem controla a fala. Valores fora do intervalo são limitados (`clamp`).
- A abertura da boca acompanha a amplitude com suavização (não passa de uma mudança de quadro para o outro).
- Com amplitude 0, a boca volta a fechar.

### Modo leve

- Configuração `low_power` (padrão `false`). Quando `true`, o rosto usa menos nós e menor taxa de quadros.
- A troca de modo não reinicia o estado atual.

### Reação ao chat

- Mensagem enviada pelo usuário → estado `thinking`.
- Resposta começando a ser falada → `speaking`.
- Fim da resposta → `idle`.
- Erro de motor → `idle`, sem deixar o rosto preso em `thinking`.

## Critérios de aceite

- **AC001:** o componente carrega offscreen sem erros de QML e exibe o número de nós definido para o modo normal — verificado por `tests/ui/test_face.py`.
- **AC002:** com `low_power = true`, o número de nós é menor que no modo normal, e a taxa de quadros alvo é menor — verificado por `tests/ui/test_face_low_power.py`.
- **AC003:** a geração de nós é determinística: duas gerações com a mesma configuração têm as mesmas coordenadas — verificado por `tests/ui/test_face.py`.
- **AC004:** a mudança para cada um dos estados `idle`, `thinking` e `speaking` atualiza a propriedade de estado do componente — verificado por `tests/ui/test_face_states.py`.
- **AC005:** em `speaking`, os nós da boca têm deslocamento vertical proporcional à amplitude; em amplitude 0 voltam à posição fechada — verificado por `tests/ui/test_face_states.py`.
- **AC006:** amplitude fora de 0 a 1 é limitada ao intervalo — verificado por `tests/ui/test_face_states.py`.
- **AC007:** estado inválido não altera o estado atual e não lança exceção — verificado por `tests/ui/test_face_states.py`.
- **AC008:** a sequência de eventos do chat (envio → `thinking`, fala → `speaking`, fim → `idle`, erro → `idle`) é respeitada — verificado por `tests/ui/test_face_chat.py` com `FakeEngine`.
- **AC009:** o componente não importa nem chama motores, voz ou disco — verificado por revisão do `code-reviewer` e por teste de importação em `tests/ui/test_face.py`.

## Desempenho

- **Modo normal:** até **500 nós** (hoje 344) e **60 quadros por segundo** alvo.
- **Modo leve (`low_power = true`):** até **160 nós** (hoje 117, sem os traços de detalhe e com a grade mais espaçada) e **30 quadros por segundo** alvo.
- O desenho usa `QQuickPaintedItem` com `QPainter` (equivalente ao `canvas` 2D), em poucos lotes por quadro: conexões agrupadas por nível de brilho (`drawLines`) e nós como sprite pré-renderizado (núcleo + halo); sem um objeto Qt por nó. `ShaderEffect` foi descartado (custo por pixel) e `QSGGeometry` também (no PySide6 os nós de cena criados em Python são apagados pelo Qt e o rosto sumia). Medido: cerca de 13 ms por quadro no modo normal e 6 ms no leve, em CPU de teste.
- Nenhuma atualização do rosto roda na thread da chamada ao motor: o rosto só recebe estado e amplitude por propriedade.
- Em `idle` e `thinking`, o rosto não redesenha a cada quadro se nada mudou visualmente.
- Teste de desempenho automatizado não é exigido; a verificação é manual no Windows, registrada no PR quando a tarefa de desenho for entregue.

## Motores e ferramentas

Não usa motor de IA nem ferramenta do registro. Funciona offline e independe do motor ativo (Claude, Gemini ou Gemma), porque só recebe estado e amplitude.

## Segurança

- Não lê nem grava dados do usuário.
- Não executa ações.
- Não envia nada a motor nem à rede.
- Conteúdo de mensagens não é exibido no rosto.

## Dados

Nenhum dado novo. Nenhuma migração.

## Questões em aberto

- Valores finais de nós e quadros por segundo — o usuário pediu o visual da imagem de referência (malha densa), então os tetos subiram para 500 nós (normal) e 160 (leve). Conferir os quadros por segundo no Windows; ajustável depois por nova decisão.
- Nenhuma outra questão aberta nesta spec.
