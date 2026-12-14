// Textos de voz: leitura em voz alta (TTS), ditado (STT) e reprodução de áudio.
export const voz = {
  falhaReproducao: 'Falha na reprodução',
  falhaSintese: 'Falha na síntese de voz',
  microfoneNaoSuportado: 'Microfone não suportado neste navegador',
  acessoMicrofoneNegado: 'Acesso ao microfone negado',
  falhaTranscricao: 'Falha na transcrição',
  falhaCarregarAudio: 'Falha ao carregar o áudio',
  falhaCarregarAudioStatus: (status: number) => `Falha ao carregar o áudio (${status})`,
} as const;
