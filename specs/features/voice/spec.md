# Voz — spec

- **Tipo:** feature
- **Status:** rascunho
- **Tarefas no plano:** F4-T01, F4-T02, F4-T03, F4-T04, F4-T05, F4-T06, F4-T07, F4-T08

## Objetivo

Permitir conversar com o Jarbas falando com ele e ouvindo a resposta, sem tirar as mãos do teclado por muito tempo. Frases simples de controle (como "que horas são") são resolvidas sem motor de IA; o resto segue ao motor ativo, com as mesmas ferramentas do chat de texto.

## Escopo

- **Dentro:** ativação por botão ou atalho (padrão); palavra de ativação "Jarbas" como opção configurável, desligada por padrão; captura do microfone; fala→texto local em pt-BR; texto→fala local; tabela fechada de comandos de voz; confirmação de ações irreversíveis; conversa completa por voz (falar → transcrever → responder → falar).
- **Fora:** serviços de voz na nuvem (contraria "local e offline primeiro"); escuta contínua sem palavra de ativação; comando de voz que vira shell ou código; widgets por voz (ficam em F5-T08); clonagem de voz; reconhecimento de quem está falando.

## Histórias de usuário

- Como usuário, quero apertar um botão (ou atalho) e falar, para fazer uma pergunta sem digitar.
- Como usuário, quero ouvir a resposta do Jarbas, para acompanhar sem olhar a tela.
- Como usuário, quero dizer "Jarbas" para ativá-lo, se eu tiver ligado essa opção, para não precisar apertar nada.
- Como usuário, quero que pedidos simples como "que horas são" sejam atendidos na hora, para não esperar o motor.
- Como usuário, quero ser perguntado antes de qualquer ação que não dá para desfazer, para não perder dados por uma frase mal entendida.

## Comportamento

### Ativação

- **Padrão: push-to-talk.** Segurar o botão da interface ou o atalho de teclado grava; soltar encerra a captura. O atalho é `talk_key` em `config.toml`, de F1 a F12 (padrão F4): teclas de função não digitam texto no chat.
- **Opcional: palavra de ativação "Jarbas".** Configuração `voice_activation = "wake_word"` em `config.toml`, desligada por padrão (`push_to_talk`). Quando ligada, o microfone fica aberto e um reconhecedor Vosk com gramática fechada (só a palavra "jarbas") escuta localmente. Depois da palavra, a fala seguinte é gravada até 1,2 s de silêncio (ou 15 s no máximo) e segue o fluxo principal; sem fala em 5 s, nada acontece. Um aviso na tela fica visível enquanto o microfone está aberto. O modelo pequeno pt-BR do Vosk fica em `<pasta de dados>/models`, baixado de forma explícita (F4-T07).
- Escuta contínua sem palavra não existe. Sem ativação, o microfone fica fechado.

### Fluxo principal

1. Usuário ativa a captura (botão, atalho ou palavra).
2. O áudio entra em um buffer em memória, com amplitude emitida para o rosto. Nada é gravado em disco.
3. Ao encerrar, a transcrição roda fora da thread da interface.
4. O texto transcrito passa pela tabela de comandos de voz (seção abaixo):
   - se a frase bate com um comando, a ferramenta correspondente roda do registro, sem motor;
   - se não bate, o texto vai ao motor ativo como uma mensagem de chat comum.
5. A resposta aparece no chat e é falada. Durante a fala, o rosto fica em `speaking` seguindo a amplitude.
6. Ao terminar, o rosto volta a `idle`.

Durante a captura o rosto fica em `idle`: a spec do rosto tem só três estados e não ganha um quarto para "ouvindo".

### Tabela inicial de comandos de voz

Lista fechada. Cada frase bate com uma ferramenta já existente no registro (`src/jarbas/tools/`). Comparação sem acento e sem maiúsculas. Frases fora da tabela vão ao motor.

| Frase (exemplos) | Ferramenta | Confirmação | Resposta falada (modelo) |
|---|---|---|---|
| "que horas são", "me diz a hora" | `get_time` | não | "São 15h42." |
| "abre o {app}" (só apps do mapa permitido) | `open_app` | não | "Abrindo {app}." |
| "lista a pasta {pasta}" | `list_dir` | não | "A pasta tem {n} itens." |
| "lê o arquivo {arquivo}" | `read_file` | não | Lê em voz alta só o início; o resto aparece no chat. |
| "grava {texto} no arquivo {arquivo}" | `write_file` | **sim** (tela e voz) | "Confirma gravar em {arquivo}? Diga sim ou não." |
| "roda o script {nome}" | `run_script` | **sim** (tela e voz) | "Confirma executar o script {nome}? Diga sim ou não." |
| "sim" / "não" | — | só responde a uma confirmação pendente | "Feito." / "Cancelado." |

- Pastas e apps que não estão na configuração são recusados falando: "Lamento, essa ação não está entre as que posso executar."
- Frase com caractere de shell (`;`, `|`, `&`, crases, `$(`, `>`) não é comando: vai ao motor como texto comum, e nunca é executada.

### Confirmação

- Ação irreversível (gravar arquivo, executar script) só roda depois de "sim" dado na tela **ou** falado, para a confirmação pendente mais recente.
- A confirmação pendente expira após 30 segundos ou quando o usuário faz outra pergunta.
- "sim" sem confirmação pendente não faz nada.
- A confirmação falada nunca serve para aprovar algo que o usuário não viu escrito na tela.

### Fala de resposta

- Mesma persona e tamanho de resposta de `specs/context.md`: 1 a 3 frases.
- Erro de transcrição ou de motor é falado com uma frase curta e o que fará em seguida, sem detalhes técnicos.
- **Voz escolhida nas configurações** (`tts_voice` em `config.toml`): uma das quatro vozes Piper pt-BR, `faber` (padrão), `cadu`, `jeff` e `edresson`, ou `windows`, a voz instalada no Windows (pyttsx3). A lista é fechada.
- As vozes Piper só são baixadas pelo botão "Baixar" da tela de configurações, para `<pasta de dados>/models/piper` (~60 MB cada). O download vem de uma revisão fixa do repositório `rhasspy/piper-voices` no Hugging Face, e cada arquivo é conferido pelo SHA-256; arquivo diferente é descartado. A fala nunca baixa nada.
- Enquanto a voz Piper escolhida não estiver baixada, o Jarbas fala com a voz do Windows, e a tela avisa isso. O botão "Ouvir" toca uma frase de amostra com a voz selecionada, sem trocar a voz salva.
- Com voz Piper, a boca do rosto segue o volume do próprio áudio; com a voz do Windows, segue o ritmo das palavras.
- **Licenças:** o pacote `piper-tts` é GPL-3.0 (distribuir o `.exe` com ele obriga a oferecer o código do Jarbas sob GPL-3.0); faber, cadu e jeff são CC0; edresson é CC BY 4.0, e a tela mostra o crédito ao TTS-Portuguese-Corpus, de Edresson Casanova.

### Erros

- Transcrição vazia ou ilegível: "Não entendi. Pode repetir?" Nenhuma ferramenta roda.
- Microfone indisponível: mensagem no chat e botão desabilitado; o chat de texto continua.
- Modelo de transcrição ausente: mensagem no chat dizendo onde baixar o modelo; sem download automático.

## Critérios de aceite

- **AC001:** a captura por push-to-talk produz um buffer de áudio e emite amplitude entre 0 e 1 com fluxo de entrada simulado — verificado por `tests/voice/test_capture.py` (F4-T02).
- **AC002:** com `activation = "push_to_talk"` (padrão), o microfone não é aberto fora de uma ativação explícita — verificado por `tests/voice/test_capture.py` (F4-T02).
- **AC003:** a transcrição roda fora da thread da interface, e um transcritor simulado devolve o texto ao chat — verificado por `tests/voice/test_stt.py` (F4-T03).
- **AC004:** a transcrição com modelo ausente devolve erro com instrução de download e não tenta baixar — verificado por `tests/voice/test_stt.py` (F4-T03).
- **AC005:** o backend de fala simulado recebe o texto da resposta e o rosto recebe amplitude de fala — verificado por `tests/voice/test_tts.py` (F4-T04).
- **AC006:** "que horas são" aciona `get_time` sem chamar o motor — verificado por `tests/voice/test_commands.py` (F4-T05).
- **AC007:** frase fora da tabela vai ao motor como mensagem de chat, e o motor simulado recebe exatamente o texto transcrito — verificado por `tests/voice/test_commands.py` (F4-T05).
- **AC008:** frase com caractere de shell nunca chega a `subprocess`, `os.system` ou `eval` — verificado por `tests/voice/test_commands.py` (F4-T05), com `subprocess` substituído por espião.
- **AC009:** "grava … no arquivo …" não grava nada sem "sim" pendente; "sim" sem pendência não faz nada; a pendência expira em 30 segundos — verificado por `tests/voice/test_commands.py` (F4-T05), com relógio simulado.
- **AC010:** pasta ou app fora da configuração é recusado com a frase padrão de recusa, sem executar nada — verificado por `tests/voice/test_commands.py` (F4-T05).
- **AC011:** o fluxo falar → transcrever → responder → falar acontece na ordem certa, com o rosto em `speaking` durante a fala e `idle` no fim — verificado por `tests/ui/test_voice_flow.py` (F4-T06), com captura, transcritor, motor e voz simulados.
- **AC012:** nenhum teste padrão carrega modelo de voz real nem chama serviço externo — verificado por `uv run pytest` (a integração com Whisper real fica marcada `model`, fora do padrão, em F4-T03).
- **AC013:** com `voice_activation = "wake_word"`, só a fala depois de "Jarbas" é entregue ao fluxo; áudio sem a palavra nunca é entregue — verificado por `tests/voice/test_wake_word.py` (F4-T07), e com o Vosk real por `tests/voice/test_wake_word_model.py` (marcado `model`).
- **AC014:** a confirmação pedida por voz aparece na tela com os botões Sim e Não, que confirmam ou cancelam a ação — verificado por `tests/ui/test_voice_flow.py` (F4-T07).
- **AC015:** a tela de configurações lista as quatro vozes Piper e a do Windows, grava só voz da lista fechada e baixa a voz escolhida em segundo plano, um download por vez — verificado por `tests/ui/test_voice_settings.py` (F4-T08).
- **AC016:** download com SHA-256 diferente do esperado não deixa arquivo na pasta; voz Piper não baixada cai na voz do Windows — verificado por `tests/voice/test_piper_voices.py` e `tests/voice/test_tts.py` (F4-T08); com os modelos reais, por `tests/voice/test_piper_model.py` (marcado `model`).

## Motores e ferramentas

- Comandos da tabela **não usam motor**: script antes de LLM.
- Frases fora da tabela vão ao motor ativo (Claude, Gemini ou Gemma) e usam as **mesmas** ferramentas do registro, com as mesmas pastas permitidas e as mesmas confirmações.
- Funciona offline: captura, fala→texto, texto→fala e a tabela de comandos não precisam de API. Conversa livre precisa de um motor; com o Gemma local, funciona offline.
- Voz não cria ferramenta nova. Qualquer ferramenta acionada por voz está no registro fechado de F3-T01.

## Segurança

- **Voz nunca vira shell.** O texto transcrito só aciona as ferramentas da tabela, por nome, com argumentos validados. Nunca é passado a `subprocess`, `os.system`, `eval` ou similar.
- **Áudio não sai do computador e não é gravado.** O buffer fica em memória e é descartado depois da transcrição. Nenhum serviço de voz na nuvem.
- **Confirmação para ações irreversíveis**, na tela e por voz, como descrito acima.
- **Escopo:** arquivos e scripts só dentro das pastas e da lista de scripts permitidos na configuração (regras 3 e 7 da constituição).
- **O que nunca vai ao motor:** o áudio e o conteúdo de arquivo lido só pela tabela. Mensagens de chat comuns vão ao motor como texto, como hoje; o motor nunca recebe o histórico de voz além do chat.
- **Transcrição no histórico:** a frase transcrita entra no histórico do chat (F1-T07), como uma mensagem digitada. Nenhum log de sistema guarda o texto transcrito.
- **Microfone:** só aberto com ativação explícita (botão, atalho ou palavra ligada pelo usuário), com indicador visível na interface enquanto captura.

## Dados

- Nenhum dado novo nesta spec. O modelo de transcrição fica em `models/`, fora do git, baixado de forma explícita (F4-T03).
- Configuração nova em `config.toml`: `voice_activation` (`push_to_talk` ou `wake_word`, padrão `push_to_talk`), `talk_key` (F1 a F12, padrão F4) e `tts_voice` (padrão `faber`). Sem migração de banco.
- Vozes Piper em `<pasta de dados>/models/piper`, fora do git, baixadas só pelo botão "Baixar" (F4-T08).

## Questões em aberto

- **Detector da palavra "Jarbas":** decidido em F4-T07 (Vosk com gramática fechada).
- **Biblioteca de fala→texto:** decidida em F4-T03 (pergunta própria no plano).
- **Mecanismo de fala:** decidido em F4-T04 (pyttsx3) e revisto em F4-T08: vozes Piper escolhidas nas configurações, com a voz do Windows como opção e reserva.
- **Frases de confirmação e tabela final:** a tabela acima é inicial. Mudanças depois passam por esta spec antes do código.
