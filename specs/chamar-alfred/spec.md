# Chamar "Alfred" por voz (palavra de ativação)

- **Tarefa do plano:** FU-T27
- **Status:** aprovada (implementada em FU-T27; falta o teste manual no Windows)

## Objetivo
Com a escuta ligada, o usuário diz "Alfred" (sozinho ou seguido do pedido) e o Alfred passa a ouvir o comando, sem clicar no microfone. A escuta é local, desligada por padrão e sempre sinalizada na tela.

## Fora do escopo
- Treinar um modelo "alfred" do openWakeWord (fica para depois; ver Riscos).
- Reconhecer quem fala (identificação de voz).
- Escuta com o app fechado: o Alfred precisa estar rodando (janela ou bandeja).
- Confirmar por voz ações irreversíveis.

## Fluxo
1. Em Configurações, o interruptor "Chamar o Alfred por voz" (desligado por padrão; guardado no `localStorage` da janela, chave `alfred.escutaPorNome`, por ser preferência deste computador) liga a escuta contínua. Ligar pede o microfone e mostra o indicador.
2. O navegador/Electron captura o microfone; um detector de voz (energia) separa trechos de fala. Só trechos com fala, de até ~4 s, vão a `POST /alfred/voz/ouvir` (Whisper local). Silêncio nunca sai do navegador. Nada sai da máquina.
3. O detector da palavra fica atrás de uma interface (`DetectorDeNome`). A primeira implementação procura "Alfred" no começo do texto transcrito (tolerando variações como "alfredo" só se confirmadas em teste). Depois pode ser trocada por openWakeWord com modelo treinado.
4. Achou "Alfred" com pedido na mesma frase: o resto da frase segue como mensagem de voz normal. Achou só "Alfred": o avatar muda de estado, toca um sinal curto e a próxima fala (até ~8 s de espera) é o comando. Sem fala, volta a escutar o nome.
5. O texto do comando entra no mesmo caminho do chat por voz: motor ativo, lista fechada de ferramentas, confirmações na tela.
6. Enquanto o Alfred fala (TTS), a escuta do nome fica pausada, para ele não se chamar com a própria voz.

## Reuso do OpenJarvis
Nenhum módulo novo do OpenJarvis. Reusa o `faster-whisper` já embutido (`voice/stt.py`), `lib/gravador.ts`, `useSpeech` e `/alfred/voz/ouvir` do Alfred.

## Dados
- Áudio: só em memória, descartado depois da transcrição. Não é gravado em disco nem enviado a nenhum motor de IA.
- Guardado: só o interruptor, no `localStorage` da janela. Nada no SQLite e sem migração.
- Ao motor de IA vai apenas o texto do comando, como no chat por voz. Trechos sem o nome são descartados e não são registrados no log (o log guarda só contagens).

## Confirmações na tela
- Ligar a escuta pede confirmação na primeira vez (aviso de que o microfone ficará aberto).
- Ações externas continuam pedindo clique de confirmação na tela.
- Por escolha do usuário, "sim"/"não" por voz valem só para ações reversíveis de baixo risco. Enviar mensagem ou e-mail, apagar e gastar sempre exigem clique. A lista de quais ferramentas são "reversíveis" é decidida na implementação e revisada: [PREENCHER].

## Textos em pt-BR
- Interruptor: "Chamar o Alfred por voz". Ajuda: "O microfone fica aberto enquanto o Alfred estiver rodando. O áudio é processado neste computador e não é gravado."
- Indicador fixo: "Ouvindo: diga “Alfred”". Ao ser chamado: "Pode falar…".
- Erros: "Não consegui abrir o microfone. Confira a permissão do Windows." / "A escuta de voz não está disponível neste computador."

## Critérios de aceite
- **CA-1:** `escuta_por_nome` nasce desligada; sem ligar, o microfone nunca é aberto (teste do hook no frontend).
- **CA-2:** com a escuta ligada o indicador "Ouvindo" fica visível em toda tela (teste de componente).
- **CA-3:** `DetectorDeNome` reconhece "Alfred", "Alfred, que horas são?" e "ei Alfred"; ignora "alfândega" e frases sem o nome (`pytest tests/voice/test_nome.py`).
- **CA-4:** só trechos com fala são enviados; silêncio não gera requisição (teste do detector de voz).
- **CA-5:** frase sem o nome é descartada sem ir ao motor, sem registro de texto no log.
- **CA-6:** a escuta do nome pausa durante a fala do Alfred.
- **CA-7:** texto de voz nunca chega a `subprocess`/`eval`; só aciona a lista fechada (teste existente de registro de ferramentas continua verde).
- **CA-8:** "sim" por voz não confirma ação irreversível; só o clique. Nesta versão não existe confirmação por voz nenhuma (só clique); a confirmação por voz de ações reversíveis fica para uma tarefa própria, depois de classificar as ferramentas.
- **CA-9 (manual, Windows):** no PC do usuário, dizer "Alfred, que horas são?" com a janela em segundo plano responde, sem clicar no microfone.

## Riscos
- Whisper como detector é provisório: usa mais CPU que um detector dedicado e tem atraso de ~1–2 s; o Whisper "base" pode errar "Alfred" em pt-BR. Mitigação: limiar de energia, trechos curtos, interface trocável.
- openWakeWord: até onde sei não há modelo "alfred" pronto (os prontos são em inglês); precisaria treinar. Lista atual de modelos não conferida.
- Falsos positivos (TV, outra pessoa dizendo "Alfred"): ações externas continuam com clique; o indicador mostra quando ele foi chamado.
- Privacidade: microfone aberto continuamente. Mitigação: desligado por padrão, indicador fixo, áudio só em memória.
- Confirmar por voz contraria parcialmente a regra do projeto: por decisão do usuário, só para ações reversíveis, e adiado (ver CA-8); atualizar `security.md` quando for feito.
