# Rosto do Jarbas: esfera de energia — spec

- **Tipo:** feature
- **Status:** rascunho
- **Tarefas no plano:** F2-T01, F2-T02, F2-T03, F2-T04, F2-T05

## Objetivo

Dar ao Jarbas um rosto visível e vivo: uma esfera de energia fluida, com correntes de luz por dentro, núcleo brilhante e uma linha de voz no centro que ondula com cada som da fala. A esfera muda de cor e de movimento conforme o Jarbas está em repouso, escutando, pensando ou falando. Assim o usuário sabe o estado do assistente sem ler a tela.

## Escopo

- **Dentro:** aparência do rosto; estados `idle`, `listening`, `thinking` e `speaking`; linha de voz seguindo o volume (0 a 1) e o formato de boca de cada fonema da voz Piper; modo leve para computadores intermediários; reação aos eventos do chat.
- **Fora:** voz (captura e síntese), motores de IA, formato de boca com a voz do Windows (ela não informa fonemas), personalização de cores pelo usuário, emoções inferidas do texto.

## Histórias de usuário

- Como usuário, quero ver a energia da esfera fluindo devagar quando o Jarbas aguarda, para saber que ele está disponível.
- Como usuário, quero ver a esfera mudar de cor e reagir à minha voz enquanto o microfone grava, para saber que ele está me escutando.
- Como usuário, quero ver a energia fluir mais rápido enquanto o Jarbas pensa, para saber que a resposta está a caminho.
- Como usuário, quero ver a linha de voz ondular com cada som da fala, para acompanhar a resposta falada.
- Como usuário em computador mais fraco, quero um modo leve, para o chat continuar fluido.

## Comportamento

### Aparência

Escolhida pelo usuário entre as opções pesquisadas (cabeça holográfica 3D, efeitos sobre o rosto 2D, esfera de energia). Desenhada em `src/jarbas/ui/qml/EnergyOrb.qml`.

- **Esfera com volume, sem contorno:** corpo iluminado de cima à esquerda (mais claro ali, quase escuro na borda), sombra suave na borda, brilho difuso perto da borda (sem linha) e um reflexo de luz em cima à esquerda. O contorno é um círculo que só ondula de leve com a voz.
- **Correntes de luz:** 8 faixas largas e suaves que fluem por dentro da esfera, curvadas como os paralelos de um globo, somando luz onde se cruzam. Sem pontos nem partículas.
- **Núcleo:** luz branca no centro, na cor do estado, que pulsa devagar e cresce com a voz.
- **Linha de voz:** no centro da esfera (ver "Linha de voz").
- **Halo** de energia atrás da esfera, na cor do estado.
- Os anéis em órbita, as partículas, a malha e a linha de contorno foram tirados a pedido do usuário.
- A esfera ocupa 34% do menor lado da área e fica centralizada, sem deformar.
- A troca de cor entre estados dura 400 ms.

### Estados

| Estado | Cor | Comportamento visual |
|---|---|---|
| `idle` (repouso) | ciano `#00e5ff` | Correntes lentas; a linha de voz respira de leve. |
| `listening` (escutando) | verde `#00ff88` | Microfone gravando (botão Falar ou palavra "Jarbas"). A linha de voz ondula com o volume do microfone. |
| `thinking` (pensando) | roxo `#a855f7` | Correntes rápidas e núcleo pulsando rápido. Linha de voz parada. |
| `speaking` (falando) | rosa `#ff2d95` | A linha de voz ondula com cada som; o núcleo cresce e as correntes se agitam com a voz. |

- A cor muda em 400 ms e o volume é suavizado (90 ms): nada corta bruscamente.
- Estado desconhecido aparece como repouso, sem erro.

### Volume

- Entrada `amplitude`: valor real entre 0 e 1. Valores fora do intervalo são limitados; `NaN` vira 0.
- Em `speaking`, é o volume da fala do Jarbas; em `listening`, o volume do microfone. Nos outros estados, é ignorado.

### Linha de voz

- Uma linha horizontal no centro: difusa e larga nas bordas, ficando fina e forte no meio (camadas sobrepostas cuja espessura cresce para as bordas, com a luz concentrada no centro e branca no traço mais fino).
- Entrada `viseme`: o formato de boca do fonema que está soando, vindo da voz Piper (`src/jarbas/voice/visemes.py`). A Piper 1.9 informa quantas amostras de áudio cada fonema ocupa (`include_alignments`, com o pacote `onnx`); cada fonema em IPA vira um formato:

| Formato | Sons | Linha |
|---|---|---|
| `open` | a, ɐ | onda alta |
| `wide` | e, ɛ, i | mais longa, onda baixa |
| `round` | o, ɔ, u, w | mais curta, onda média |
| `closed` | m, b, p | reta |
| `teeth` | f, v | quase reta e longa |
| `narrow` | outras consoantes | onda baixa |
| `rest` | pausa, pontuação | quase reta |

- Acento tônico, alongamento e diacríticos (como o til) não mudam a boca: herdam o formato anterior.
- O formato é enviado quando muda, bloco a bloco do áudio tocado (50 ms), e volta a vazio no fim da fala.
- A altura da onda em `speaking` é a do formato vezes `0,6 + 0,4 × volume`. Sem formato (voz do Windows, modelo sem alinhamento ou valor desconhecido), a onda segue só o volume.
- Em `listening`, a onda é baixa (25% do volume); em `idle` e `thinking`, a linha só respira. O formato é ignorado fora de `speaking`.
- Altura e comprimento mudam em 70 ms, para a linha não pular.

### Modo leve

- Configuração `low_power` (padrão `false`). Quando `true`, o rosto desenha a 30 quadros por segundo (em vez de 60), com 4 correntes de luz (em vez de 8), sem o halo e com menos camadas nas correntes e na linha de voz.
- A troca de modo não reinicia o estado atual.

### Reação ao chat e ao microfone

- Microfone começa a gravar (botão Falar ou palavra "Jarbas") com o rosto em repouso → `listening`; para de gravar → `idle`. Se o Jarbas estiver pensando ou falando, o microfone não interrompe o estado.
- Mensagem enviada pelo usuário → `thinking`.
- Resposta começando a ser falada → `speaking`; cada fonema da Piper atualiza a linha de voz.
- Fim da resposta → `idle`.
- Erro de motor → `idle`, sem deixar o rosto preso em `thinking`.

## Critérios de aceite

- **AC001:** o componente carrega offscreen sem erros de QML, desenha e tem 8 correntes de luz — verificado por `tests/ui/test_face.py`.
- **AC002:** com `low_power = true`, a taxa de quadros alvo e o número de correntes são menores — verificado por `tests/ui/test_face_low_power.py`.
- **AC003:** cada fonema da Piper vira um formato de boca, marcas herdam o formato anterior, e o formato que soa em cada bloco de áudio chega ao controlador e volta a vazio no fim da fala — verificado por `tests/voice/test_visemes.py`, `tests/voice/test_piper_voices.py` e `tests/ui/test_voice_flow.py`.
- **AC004:** cada um dos estados `idle`, `listening`, `thinking` e `speaking` é mostrado com cor própria, com transição suave — verificado por `tests/ui/test_face_states.py`.
- **AC005:** em `speaking` sem fonemas, a onda da linha acompanha o volume; em `listening`, mexe pouco; em `idle` e `thinking`, fica parada — verificado por `tests/ui/test_face_states.py`.
- **AC006:** volume fora de 0 a 1 (e `NaN`) é limitado — verificado por `tests/ui/test_face_states.py`.
- **AC007:** estado desconhecido aparece como repouso, sem erro — verificado por `tests/ui/test_face_states.py`.
- **AC008:** a sequência de eventos do chat e do microfone (gravando → `listening`, envio → `thinking`, fala → `speaking`, fim → `idle`, erro → `idle`; microfone não interrompe resposta) é respeitada — verificado por `tests/ui/test_face_chat.py` com `FakeEngine`.
- **AC009:** o componente só recebe estado, volume, formato de boca e modo leve; não acessa chat, voz nem motores — verificado por `tests/ui/test_face.py`.
- **AC010:** ao falar, a linha de voz toma a forma de cada som (onda alta em `open`, reta em `closed`, mais curta em `round`, mais longa em `wide`); formato vazio ou desconhecido segue o volume; fora da fala, o formato é ignorado — verificado por `tests/ui/test_face_states.py`.

## Desempenho

- **Modo normal:** 60 quadros por segundo alvo. **Modo leve:** 30 quadros por segundo, sem o halo.
- O desenho é um `Canvas` 2D do QML (`EnergyOrb.qml`) com desenho em thread própria (`Canvas.Threaded`), para a tela não travar. A cada quadro: um contorno, 8 correntes (3 traços cada), gradientes de luz e sombra e a linha de voz (4 camadas). Medido em teste offscreen (software, 4 núcleos): 60 quadros por segundo.
- Qt Quick 3D foi descartado para o rosto: não funciona sem placa de vídeo nem nos testes offscreen.
- Nenhuma atualização do rosto roda na thread da chamada ao motor: o rosto só recebe estado, volume e formato de boca por propriedade. O volume do microfone chega da thread de áudio, e o volume e o formato de boca da fala chegam da thread de fala, todos por sinal enfileirado.
- Teste de desempenho automatizado não é exigido; a verificação é manual no Windows.

## Motores e ferramentas

Não usa motor de IA nem ferramenta do registro. Funciona offline e independe do motor ativo (Claude, Gemini ou Gemma), porque só recebe estado, volume e formato de boca. Os fonemas vêm da voz Piper local, sem rede.

## Segurança

- Não lê nem grava dados do usuário.
- Não executa ações.
- Não envia nada a motor nem à rede.
- Conteúdo de mensagens não é exibido no rosto.

## Dados

Nenhum dado novo. Nenhuma migração.

## Questões em aberto

- O mapa de fonemas para formatos de boca foi feito para o português da Piper (espeak-ng); ainda não foi testado com uma voz real, porque a voz não pôde ser baixada no ambiente de desenvolvimento. Verificar no Windows.
- A cor do estado `thinking` (roxo) foi escolhida para combinar com as outras. Ajustável.
