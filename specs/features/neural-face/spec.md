# Rosto do Jarbas: esfera de energia — spec

- **Tipo:** feature
- **Status:** rascunho
- **Tarefas no plano:** F2-T01, F2-T02, F2-T03, F2-T04, F2-T05

## Objetivo

Dar ao Jarbas um rosto visível e vivo: uma esfera de energia feita de partículas, com núcleo brilhante, anéis em órbita e um anel de voz no centro que forma cada som da fala. A esfera muda de cor e de movimento conforme o Jarbas está em repouso, escutando, pensando ou falando. Assim o usuário sabe o estado do assistente sem ler a tela.

## Escopo

- **Dentro:** aparência do rosto; estados `idle`, `listening`, `thinking` e `speaking`; anel de voz seguindo o volume (0 a 1) e o formato de boca de cada fonema da voz Piper; modo leve para computadores intermediários; reação aos eventos do chat.
- **Fora:** voz (captura e síntese), motores de IA, formato de boca com a voz do Windows (ela não informa fonemas), personalização de cores pelo usuário, emoções inferidas do texto.

## Histórias de usuário

- Como usuário, quero ver a esfera girando devagar quando o Jarbas aguarda, para saber que ele está disponível.
- Como usuário, quero ver a esfera mudar de cor e reagir à minha voz enquanto o microfone grava, para saber que ele está me escutando.
- Como usuário, quero ver a esfera girar mais rápido enquanto o Jarbas pensa, para saber que a resposta está a caminho.
- Como usuário, quero ver o anel de voz formar cada som da fala, para acompanhar a resposta falada.
- Como usuário em computador mais fraco, quero um modo leve, para o chat continuar fluido.

## Comportamento

### Aparência

Escolhida pelo usuário entre as opções pesquisadas (cabeça holográfica 3D, efeitos sobre o rosto 2D, esfera de energia). Desenhada em `src/jarbas/ui/qml/EnergyOrb.qml`.

- **Partículas:** 520 pontos espalhados por igual numa esfera (espiral de Fibonacci). A esfera gira e é inclinada; as partículas da frente são maiores, brancas e com brilho; as de trás, menores e mais apagadas. Duas ondas percorrem a superfície, e a voz empurra as partículas para fora (ou puxa para dentro, ao escutar).
- **Malha:** meridianos e paralelos finos que giram junto com a esfera, mais fortes na frente.
- **Núcleo:** brilho branco no centro, na cor do estado, que pulsa devagar e cresce com a voz.
- **Anéis em órbita:** três elipses inclinadas em volta da esfera, cada uma com uma faísca que corre por ela.
- **Anel de voz:** curva brilhante no centro da esfera (ver "Anel de voz").
- **Halo** de energia atrás da esfera, na cor do estado.
- A esfera ocupa 30% do menor lado da área e fica centralizada, sem deformar.
- A troca de cor entre estados dura 400 ms.

### Estados

| Estado | Cor | Comportamento visual |
|---|---|---|
| `idle` (repouso) | ciano `#00e5ff` | Giro lento; o anel de voz é uma linha fina que respira. |
| `listening` (escutando) | verde `#00ff88` | Microfone gravando (botão Falar ou palavra "Jarbas"). O anel de voz vira uma onda que segue o volume do microfone, e as partículas são puxadas para dentro. |
| `thinking` (pensando) | roxo `#a855f7` | Giro e faíscas rápidos, ondas mais fortes, núcleo pulsando rápido. Anel de voz parado. |
| `speaking` (falando) | rosa `#ff2d95` | O anel de voz forma cada som; o núcleo cresce e as partículas são empurradas com a voz. |

- A cor muda em 400 ms e o volume é suavizado (90 ms): nada corta bruscamente.
- Estado desconhecido aparece como repouso, sem erro.

### Volume

- Entrada `amplitude`: valor real entre 0 e 1. Valores fora do intervalo são limitados; `NaN` vira 0.
- Em `speaking`, é o volume da fala do Jarbas; em `listening`, o volume do microfone. Nos outros estados, é ignorado.

### Anel de voz

- Entrada `viseme`: o formato de boca do fonema que está soando, vindo da voz Piper (`src/jarbas/voice/visemes.py`). A Piper 1.9 informa quantas amostras de áudio cada fonema ocupa (`include_alignments`, com o pacote `onnx`); cada fonema em IPA vira um formato:

| Formato | Sons | Anel |
|---|---|---|
| `open` | a, ɐ | bem aberto |
| `wide` | e, ɛ, i | esticado e pouco aberto |
| `round` | o, ɔ, u, w | estreito e arredondado |
| `closed` | m, b, p | fechado |
| `teeth` | f, v | quase fechado e esticado |
| `narrow` | outras consoantes | entreaberto |
| `rest` | pausa, pontuação | parado |

- Acento tônico, alongamento e diacríticos (como o til) não mudam a boca: herdam o formato anterior.
- O formato é enviado quando muda, bloco a bloco do áudio tocado (50 ms), e volta a vazio no fim da fala.
- A abertura do anel em `speaking` é a do formato vezes `0,6 + 0,4 × volume`. Sem formato (voz do Windows, modelo sem alinhamento ou valor desconhecido), a abertura segue só o volume.
- Em `listening`, o anel abre só um pouco (25% do volume); em `idle` e `thinking`, fica parado. O formato é ignorado fora de `speaking`.
- Abertura e largura mudam em 70 ms, para o anel não pular.

### Modo leve

- Configuração `low_power` (padrão `false`). Quando `true`, o rosto desenha a 30 quadros por segundo (em vez de 60), com 260 partículas (em vez de 520), sem o halo, sem o brilho das partículas e com o anel de voz em um traço só.
- A troca de modo não reinicia o estado atual.

### Reação ao chat e ao microfone

- Microfone começa a gravar (botão Falar ou palavra "Jarbas") com o rosto em repouso → `listening`; para de gravar → `idle`. Se o Jarbas estiver pensando ou falando, o microfone não interrompe o estado.
- Mensagem enviada pelo usuário → `thinking`.
- Resposta começando a ser falada → `speaking`; cada fonema da Piper atualiza o anel de voz.
- Fim da resposta → `idle`.
- Erro de motor → `idle`, sem deixar o rosto preso em `thinking`.

## Critérios de aceite

- **AC001:** o componente carrega offscreen sem erros de QML, desenha e tem 520 partículas — verificado por `tests/ui/test_face.py`.
- **AC002:** com `low_power = true`, a taxa de quadros alvo e o número de partículas são menores — verificado por `tests/ui/test_face_low_power.py`.
- **AC003:** cada fonema da Piper vira um formato de boca, marcas herdam o formato anterior, e o formato que soa em cada bloco de áudio chega ao controlador e volta a vazio no fim da fala — verificado por `tests/voice/test_visemes.py`, `tests/voice/test_piper_voices.py` e `tests/ui/test_voice_flow.py`.
- **AC004:** cada um dos estados `idle`, `listening`, `thinking` e `speaking` é mostrado com cor própria, com transição suave — verificado por `tests/ui/test_face_states.py`.
- **AC005:** em `speaking` sem fonemas, a abertura do anel acompanha o volume; em `listening`, mexe pouco; em `idle` e `thinking`, fica parado — verificado por `tests/ui/test_face_states.py`.
- **AC006:** volume fora de 0 a 1 (e `NaN`) é limitado — verificado por `tests/ui/test_face_states.py`.
- **AC007:** estado desconhecido aparece como repouso, sem erro — verificado por `tests/ui/test_face_states.py`.
- **AC008:** a sequência de eventos do chat e do microfone (gravando → `listening`, envio → `thinking`, fala → `speaking`, fim → `idle`, erro → `idle`; microfone não interrompe resposta) é respeitada — verificado por `tests/ui/test_face_chat.py` com `FakeEngine`.
- **AC009:** o componente só recebe estado, volume, formato de boca e modo leve; não acessa chat, voz nem motores — verificado por `tests/ui/test_face.py`.
- **AC010:** ao falar, o anel de voz toma a forma de cada som (aberto em `open`, fechado em `closed`, estreito em `round`, esticado em `wide`); formato vazio ou desconhecido segue o volume; fora da fala, o formato é ignorado — verificado por `tests/ui/test_face_states.py`.

## Desempenho

- **Modo normal:** 60 quadros por segundo alvo. **Modo leve:** 30 quadros por segundo, sem o halo.
- O desenho é um `Canvas` 2D do QML (`EnergyOrb.qml`) com desenho em thread própria (`Canvas.Threaded`), para a tela não travar. As partículas são calculadas uma vez; a cada quadro só giram e ondulam, e são desenhadas em poucos traços (um por camada de profundidade). Medido em teste offscreen (software, 4 núcleos): 60 quadros por segundo.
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
