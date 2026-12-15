// Textos de voz: leitura em voz alta (TTS), ditado (STT) e reprodução de áudio.
export const voz = {
  falhaReproducao: 'Falha na reprodução',
  falhaSintese: 'Falha na síntese de voz',
  microfoneNaoSuportado: 'Microfone não suportado neste navegador',
  acessoMicrofoneNegado: 'Acesso ao microfone negado',
  microfoneBloqueado:
    'O microfone está bloqueado. Libere em Configurações do Windows > Privacidade > Microfone.',
  microfoneNaoEncontrado: 'Nenhum microfone encontrado. Conecte um e tente de novo.',
  microfoneEmUso: 'O microfone está em uso por outro programa. Feche-o e tente de novo.',
  falhaTranscricao: 'Falha na transcrição',
  falhaCarregarAudio: 'Falha ao carregar o áudio',
  falhaCarregarAudioStatus: (status: number) => `Falha ao carregar o áudio (${status})`,
  escuta: {
    titulo: 'Chamar o Alfred por voz',
    ajuda:
      'O microfone fica aberto enquanto o Alfred estiver rodando. O áudio é processado neste computador e não é gravado.',
    confirmar:
      'Ligar deixa o microfone aberto o tempo todo para ouvir “Alfred”. O áudio fica neste computador. Ligar?',
    ouvindo: 'Ouvindo: diga “Alfred”',
    chamado: 'Pode falar…',
    processando: 'Entendendo…',
    semMicrofone: 'Não consegui abrir o microfone. Confira a permissão do Windows.',
    indisponivel: 'A escuta de voz não está disponível neste computador.',
  },
} as const;
