# Rosto em rede neural — spec

- **Tipo:** feature
- **Status:** rascunho
- **Tarefas no plano:** F2-T01, F2-T02, F2-T03, F2-T04, F2-T05

## Objetivo

Dar ao Jarbas um rosto visível e vivo: neurônios e sinapses luminosos que formam uma cabeça, com olhos digitais e boca articulada, mudando de cor e de movimento conforme o Jarbas está em repouso, escutando, pensando ou falando. Assim o usuário sabe o estado do assistente sem ler a tela.

## Escopo

- **Dentro:** aparência do rosto; estados `idle`, `listening`, `thinking` e `speaking`; boca e olhos seguindo o volume (0 a 1); modo leve para computadores intermediários; reação aos eventos do chat.
- **Fora:** voz (captura e síntese), motores de IA, expressões faciais além dos três estados, personalização de cores pelo usuário, emoções inferidas do texto.

## Histórias de usuário

- Como usuário, quero ver o rosto pulsando devagar quando o Jarbas aguarda, para saber que ele está disponível.
- Como usuário, quero ver o rosto mudar de cor e reagir à minha voz enquanto o microfone grava, para saber que ele está me escutando.
- Como usuário, quero ver a rede pulsar mais rápido enquanto o Jarbas pensa, para saber que a resposta está a caminho.
- Como usuário, quero ver a boca abrir e fechar conforme a fala, para acompanhar a resposta falada.
- Como usuário em computador mais fraco, quero um modo leve, para o chat continuar fluido.

## Comportamento

### Aparência

Ideia do usuário (rede neural com pontos nos traços do rosto, ligados aos vizinhos como sinapses), com o contorno de uma cabeça de verdade em vez de uma elipse. A malha é gerada em `faceMesh.js` e desenhada em `NeuralFace.qml`.

- **Linhas do rosto** (neurônios em sequência, com traço mais forte): contorno da cabeça com têmporas, maçãs, mandíbula e queixo; orelhas; pescoço e ombros; olhos amendoados com íris, pupila e dobra da pálpebra; sobrancelhas em duas fileiras; nariz (ponte, asas, narinas e ponta); lábio de cima com o arco do cupido, linha da boca e lábio de baixo; maçãs do rosto, sulcos do nariz até a boca, dobra do queixo e linha do cabelo.
- **Malha neural:** nós internos espalhados sem amontoar, dentro da cabeça, no pescoço e nos ombros. Cada nó se liga aos 5 vizinhos mais próximos a menos de 0,9 unidade; quanto mais perto, mais forte a linha. Ao todo, 518 neurônios e 1541 sinapses.
- A semente do sorteio é fixa (42), então o rosto é o mesmo em toda execução.
- Cada neurônio tem brilho externo na cor do estado e núcleo branco. As pupilas são maiores.
- **Onda de brilho** percorrendo as sinapses: sai do centro em repouso, do alto da cabeça ao pensar e da boca ao falar, e entra no rosto ao escutar.
- **Boca:** os lábios se afastam conforme o volume (o de baixo mais que o de cima), os cantos ficam no lugar, o queixo acompanha e o interior da boca brilha. O pescoço e os ombros ficam parados.
- **Olhos:** piscam a cada 4,5 s (menos ao escutar). Ao escutar, abrem conforme o volume e as sobrancelhas sobem. Ao pensar, a ponta de dentro das sobrancelhas desce.
- **Halo** de energia atrás da cabeça, na cor do estado.
- O desenho mantém a proporção (8,4 x 11,4 unidades) e se ajusta ao espaço da tela sem deformar.
- A troca de cor entre estados dura 400 ms.

### Estados

| Estado | Cor | Comportamento visual |
|---|---|---|
| `idle` (repouso) | ciano `#00f0ff` | Onda lenta saindo do centro. Boca fechada; olhos piscam. |
| `listening` (escutando) | verde `#00ff88` | Microfone gravando (botão Falar ou palavra "Jarbas"). Olhos abrem e sobrancelhas sobem com o volume do microfone; a onda entra no rosto; boca mexe pouco. |
| `thinking` (pensando) | roxo `#a855f7` | Onda rápida saindo do alto da cabeça; sobrancelhas franzem. Boca fechada. |
| `speaking` (falando) | rosa `#ff007f` | Boca e queixo abrem conforme o volume da fala; a onda sai da boca; neurônios e pupilas crescem com a voz. |

- A cor muda em 400 ms e o volume é suavizado (90 ms): nada corta bruscamente.
- Estado desconhecido aparece como repouso, sem erro.

### Volume

- Entrada `amplitude`: valor real entre 0 e 1. Valores fora do intervalo são limitados; `NaN` vira 0.
- Em `speaking`, é o volume da fala do Jarbas; em `listening`, o volume do microfone. Nos outros estados, é ignorado.
- Com volume 0, a boca volta a fechar.

### Modo leve

- Configuração `low_power` (padrão `false`). Quando `true`, o rosto desenha a 30 quadros por segundo (em vez de 60) e sem o halo.
- A troca de modo não reinicia o estado atual.

### Reação ao chat e ao microfone

- Microfone começa a gravar (botão Falar ou palavra "Jarbas") com o rosto em repouso → `listening`; para de gravar → `idle`. Se o Jarbas estiver pensando ou falando, o microfone não interrompe o estado.
- Mensagem enviada pelo usuário → `thinking`.
- Resposta começando a ser falada → `speaking`.
- Fim da resposta → `idle`.
- Erro de motor → `idle`, sem deixar o rosto preso em `thinking`.

## Critérios de aceite

- **AC001:** o componente carrega offscreen sem erros de QML, desenha e tem 518 neurônios e 1541 sinapses — verificado por `tests/ui/test_face.py`.
- **AC002:** com `low_power = true`, a taxa de quadros alvo é menor — verificado por `tests/ui/test_face_low_power.py`.
- **AC003:** a malha é determinística (duas gerações dão o mesmo resultado) e fica dentro da área do rosto — verificado por `tests/ui/test_face.py`.
- **AC004:** cada um dos estados `idle`, `listening`, `thinking` e `speaking` é mostrado com cor própria, com transição suave — verificado por `tests/ui/test_face_states.py`.
- **AC005:** em `speaking`, a abertura da boca acompanha o volume; em `listening`, mexe pouco; em `idle` e `thinking`, fica fechada — verificado por `tests/ui/test_face_states.py`.
- **AC006:** volume fora de 0 a 1 (e `NaN`) é limitado — verificado por `tests/ui/test_face_states.py`.
- **AC007:** estado desconhecido aparece como repouso, sem erro — verificado por `tests/ui/test_face_states.py`.
- **AC008:** a sequência de eventos do chat e do microfone (gravando → `listening`, envio → `thinking`, fala → `speaking`, fim → `idle`, erro → `idle`; microfone não interrompe resposta) é respeitada — verificado por `tests/ui/test_face_chat.py` com `FakeEngine`.
- **AC009:** o componente só recebe estado, volume e modo leve; não acessa chat, voz nem motores — verificado por `tests/ui/test_face.py`.

## Desempenho

- **Modo normal:** 60 quadros por segundo alvo. **Modo leve:** 30 quadros por segundo, sem o halo.
- O desenho é um `Canvas` 2D do QML (`NeuralFace.qml`) com desenho em thread própria (`Canvas.Threaded`), para a tela não travar. A malha é gerada uma vez ao carregar; a cada quadro só os nós da boca, olhos e sobrancelhas se movem, as sinapses são desenhadas em 8 traços (um por intensidade) e as linhas do rosto em mais um. Medido em teste offscreen (software, 4 núcleos): 60 quadros por segundo.
- Nenhuma atualização do rosto roda na thread da chamada ao motor: o rosto só recebe estado e volume por propriedade. O volume do microfone chega da thread de áudio por sinal enfileirado.
- Teste de desempenho automatizado não é exigido; a verificação é manual no Windows.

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

- O script original do usuário (elipse com NumPy) virou um "ovo" na tela; o contorno passou a ser o de uma cabeça, com orelhas, pescoço e ombros. Os nós internos usam o gerador próprio do `faceMesh.js`, não o do NumPy.
- A cor do estado `thinking` (roxo) foi escolhida para combinar com as outras. Ajustável.
- Nenhuma outra questão aberta nesta spec.
