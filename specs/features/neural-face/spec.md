# Rosto do Jarbas (Matrix) — spec

- **Tipo:** feature
- **Status:** rascunho
- **Tarefas no plano:** F2-T01, F2-T02, F2-T03, F2-T04, F2-T05

## Objetivo

Dar ao Jarbas um rosto visível e vivo: uma chuva de código no estilo do filme *Matrix* em que o rosto surge da própria chuva, mostrando se o Jarbas está ocioso, pensando ou falando. Assim o usuário sabe o estado do assistente sem ler a tela.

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

- O rosto é uma **chuva de código** densa (referência: a cena do filme *Matrix* em que uma figura é formada pela própria chuva; imagens fornecidas pelo usuário). Não há contorno nem traços desenhados por cima: o rosto aparece porque o código fica mais forte onde a luz bate nele.
- A tela é uma grade de glifos pequenos. Em cada coluna, duas gotas descem em velocidades próprias: a **cabeça** é quase branca e deixa um **rastro** verde que apaga; ao passar do fundo, a gota volta ao topo depois de uma pausa própria.
- A figura é um **mordomo idoso** (traços inspirados numa foto de referência do usuário, sem copiá-la nem reproduzir uma pessoa real): rosto alongado com maxilar estreito, cabelo grisalho penteado para trás com fios visíveis, orelhas, sobrancelhas grossas, **óculos redondos** (aros, ponte e hastes acesos, lentes mais escuras com reflexo), nariz longo, rugas na testa, sulcos do nariz à boca, **meio sorriso**, colarinho branco, gravata preta e smoking.
- A figura é um relevo 3D iluminado de frente e um pouco de cima e da esquerda, com cor própria por parte (camisa clara, paletó escuro, gravata quase preta, aros dos óculos acesos). Dentro da figura, todo glifo fica aceso na proporção da luz e mais forte onde passa um rastro; as partes mais iluminadas ganham realce quase branco. Por baixo dos glifos, um brilho suave acompanha a luz da figura, para o rosto ter corpo (só com os traços finos dos glifos ele perde contraste). Fora da figura, só a chuva de fundo, fraca.
- Os glifos são katakana de meia largura (parte deles espelhada, como no filme), dígitos e alguns símbolos. Cada célula troca de glifo em ritmo próprio; algumas trocam rápido.
- Brilho difuso ("bloom"): a imagem do quadro é somada por cima de si mesma, reduzida e ampliada.
- Cores em verde Matrix sobre fundo preto.
- A geração é determinística: a mesma configuração sempre produz a mesma figura, e o mesmo instante, o mesmo quadro.

### Estados

| Estado | Comportamento visual |
|---|---|
| `idle` | Chuva na velocidade normal; o brilho geral pulsa devagar. Boca fechada (uma linha de sombra). |
| `thinking` | Chuva acelera até 1,8 vez e uma onda de brilho percorre as colunas. Boca fechada. |
| `speaking` | A sombra da boca (que segue a curva do meio sorriso) fica mais alta e mais larga conforme a amplitude; o resto segue `idle`. |

- A transição entre estados dura 300 ms e não corta bruscamente; a aceleração da chuva não faz as colunas saltarem.
- Estado desconhecido não é aceito: o componente mantém o último estado válido e registra o erro sem travar.

### Amplitude da fala

- Entrada: valor real entre 0 e 1, recebido de quem controla a fala. Valores fora do intervalo são limitados (`clamp`).
- A abertura da boca acompanha a amplitude com suavização (não passa de uma mudança de quadro para o outro).
- Com amplitude 0, a boca volta a fechar.

### Modo leve

- Configuração `low_power` (padrão `false`). Quando `true`, o rosto usa menos colunas e linhas (glifos maiores, mesma proporção) e menor taxa de quadros.
- A troca de modo não reinicia o estado atual.

### Reação ao chat

- Mensagem enviada pelo usuário → estado `thinking`.
- Resposta começando a ser falada → `speaking`.
- Fim da resposta → `idle`.
- Erro de motor → `idle`, sem deixar o rosto preso em `thinking`.

## Critérios de aceite

- **AC001:** o componente carrega offscreen sem erros de QML e exibe o número de colunas definido para o modo normal — verificado por `tests/ui/test_face.py`.
- **AC002:** com `low_power = true`, o número de colunas e de células é menor que no modo normal, e a taxa de quadros alvo é menor — verificado por `tests/ui/test_face_low_power.py`.
- **AC003:** a geração é determinística: duas gerações com a mesma configuração têm a mesma figura e o mesmo quadro no mesmo instante — verificado por `tests/ui/test_face.py`.
- **AC004:** a mudança para cada um dos estados `idle`, `thinking` e `speaking` atualiza a propriedade de estado do componente — verificado por `tests/ui/test_face_states.py`.
- **AC005:** em `speaking`, a abertura da boca é proporcional à amplitude e escurece a região da boca; em amplitude 0, ou fora de `speaking`, a boca fica fechada — verificado por `tests/ui/test_face_states.py`.
- **AC006:** amplitude fora de 0 a 1 é limitada ao intervalo — verificado por `tests/ui/test_face_states.py`.
- **AC007:** estado inválido não altera o estado atual e não lança exceção — verificado por `tests/ui/test_face_states.py`.
- **AC008:** a sequência de eventos do chat (envio → `thinking`, fala → `speaking`, fim → `idle`, erro → `idle`) é respeitada — verificado por `tests/ui/test_face_chat.py` com `FakeEngine`.
- **AC009:** o componente não importa nem chama motores, voz ou disco — verificado por revisão do `code-reviewer` e por teste de importação em `tests/ui/test_face.py`.

## Desempenho

- **Modo normal:** grade de **128 x 56** glifos (células de 5 x 8 pixels, imagem interna de 640 x 448) e **60 quadros por segundo** alvo.
- **Modo leve (`low_power = true`):** grade de **80 x 32** glifos (células de 8 x 14, mesma imagem interna) e **30 quadros por segundo** alvo.
- O desenho usa `QQuickPaintedItem` com `QPainter`, mas os glifos são compostos com **numpy**: um atlas de máscaras (cada glifo desenhado 4 vezes maior e reduzido, para ficar nítido) é indexado pela grade, tingido pelo brilho de cada célula em aritmética inteira e entregue como uma `QImage` só. Depois, quatro `drawImage` por quadro (o brilho da figura, os glifos e duas camadas de brilho difuso). Em ponto flutuante a composição levava ~10 ms; em inteiros, ~3 ms. `drawPixmapFragments` foi descartado porque a ligação do PySide6 aceita um fragmento só. Medido: cerca de 8 ms por quadro nos dois modos, a 456 x 280, em CPU de teste.
- `numpy` é dependência direta (já vinha com o `faster-whisper`).
- Nenhuma atualização do rosto roda na thread da chamada ao motor: o rosto só recebe estado e amplitude por propriedade.
- A chuva está sempre em movimento, então o rosto redesenha a cada quadro enquanto está visível; escondido, o relógio de quadros para.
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

- Conferir no Windows os quadros por segundo e a fonte dos katakana (MS Gothic, Yu Gothic ou Meiryo, de fábrica no Windows).
- Nenhuma outra questão aberta nesta spec.
