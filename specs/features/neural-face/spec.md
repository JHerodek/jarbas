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

Desenho do usuário (código QML enviado por ele), adaptado ao Jarbas.

- 22 **neurônios** (nós) e 39 **sinapses** (conexões) fixos formam a cabeça: contorno, testa, sobrancelhas, nariz e bochechas. Cada nó tem núcleo branco e halo na cor do estado; cada sinapse pulsa de brilho em fase própria.
- Dois **olhos digitais**: anel, pupila na cor do estado e ponto branco no centro.
- **Boca articulada**: lábio de cima e de baixo em curvas, que abrem conforme o volume.
- **Halo** de energia atrás da cabeça, na cor do estado.
- O desenho mantém a proporção original (500 x 460) e se ajusta ao espaço da tela sem deformar.
- A troca de cor entre estados dura 400 ms.

### Estados

| Estado | Cor | Comportamento visual |
|---|---|---|
| `idle` (repouso) | ciano `#00d4ff` | Sinapses pulsam devagar. Boca fechada. |
| `listening` (escutando) | verde `#00ff88` | Microfone gravando (botão Falar ou palavra "Jarbas"). Anéis dos olhos abrem e acompanham o volume do microfone; boca mexe pouco, com linha de frequência. |
| `thinking` (pensando) | roxo `#a855f7` | A rede pulsa mais rápido. Boca fechada. |
| `speaking` (falando) | rosa `#ff007f` | Boca abre conforme o volume da fala; nós e pupilas crescem com a voz; linha de frequência na boca. |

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

- **AC001:** o componente carrega offscreen sem erros de QML, desenha e tem 22 nós e 39 conexões — verificado por `tests/ui/test_face.py`.
- **AC002:** com `low_power = true`, a taxa de quadros alvo é menor — verificado por `tests/ui/test_face_low_power.py`.
- **AC003:** o desenho é determinístico: nós e conexões são dados fixos, dentro da área do rosto — verificado por `tests/ui/test_face.py`.
- **AC004:** cada um dos estados `idle`, `listening`, `thinking` e `speaking` é mostrado com cor própria, com transição suave — verificado por `tests/ui/test_face_states.py`.
- **AC005:** em `speaking`, a abertura da boca acompanha o volume; em `listening`, mexe pouco; em `idle` e `thinking`, fica fechada — verificado por `tests/ui/test_face_states.py`.
- **AC006:** volume fora de 0 a 1 (e `NaN`) é limitado — verificado por `tests/ui/test_face_states.py`.
- **AC007:** estado desconhecido aparece como repouso, sem erro — verificado por `tests/ui/test_face_states.py`.
- **AC008:** a sequência de eventos do chat e do microfone (gravando → `listening`, envio → `thinking`, fala → `speaking`, fim → `idle`, erro → `idle`; microfone não interrompe resposta) é respeitada — verificado por `tests/ui/test_face_chat.py` com `FakeEngine`.
- **AC009:** o componente só recebe estado, volume e modo leve; não acessa chat, voz nem motores — verificado por `tests/ui/test_face.py`.

## Desempenho

- **Modo normal:** 60 quadros por segundo alvo. **Modo leve:** 30 quadros por segundo, sem o halo.
- O desenho é um `Canvas` 2D do QML (`NeuralFace.qml`), com 22 nós e 39 conexões: leve para qualquer computador.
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

- A cor do estado `thinking` (roxo) não estava no desenho original, que só tinha repouso, escutando e falando; foi escolhida para combinar com as outras. Ajustável.
- Nenhuma outra questão aberta nesta spec.
