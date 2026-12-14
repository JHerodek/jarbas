/**
 * Grava o áudio do microfone em WAV PCM 16 bits, mono, no navegador (F7-T07).
 *
 * O MediaRecorder do Chromium grava webm; a escuta do Alfred aceita só WAV (`voice/stt.py`).
 * Por isso o áudio é decodificado e reescrito aqui, sem dependência nova no servidor.
 */

interface AmostrasDeCanais {
  numberOfChannels: number;
  length: number;
  getChannelData(canal: number): Float32Array;
}

/** Média dos canais em um só. */
export function mixarMono(buffer: AmostrasDeCanais): Float32Array {
  const saida = new Float32Array(buffer.length);
  for (let c = 0; c < buffer.numberOfChannels; c += 1) {
    const canal = buffer.getChannelData(c);
    for (let i = 0; i < buffer.length; i += 1) {
      saida[i] += canal[i] / buffer.numberOfChannels;
    }
  }
  return saida;
}

/** Cabeçalho RIFF/WAVE de 44 bytes + amostras PCM 16 bits, mono. */
export function codificarWav(amostras: Float32Array, taxa: number): Blob {
  const tamanhoDados = amostras.length * 2;
  const dados = new DataView(new ArrayBuffer(44 + tamanhoDados));
  const escreverTexto = (posicao: number, texto: string) => {
    for (let i = 0; i < texto.length; i += 1) dados.setUint8(posicao + i, texto.charCodeAt(i));
  };
  escreverTexto(0, 'RIFF');
  dados.setUint32(4, 36 + tamanhoDados, true);
  escreverTexto(8, 'WAVE');
  escreverTexto(12, 'fmt ');
  dados.setUint32(16, 16, true); // tamanho do bloco fmt
  dados.setUint16(20, 1, true); // PCM
  dados.setUint16(22, 1, true); // mono
  dados.setUint32(24, taxa, true);
  dados.setUint32(28, taxa * 2, true); // bytes por segundo
  dados.setUint16(32, 2, true); // bytes por quadro
  dados.setUint16(34, 16, true); // bits por amostra
  escreverTexto(36, 'data');
  dados.setUint32(40, tamanhoDados, true);
  for (let i = 0; i < amostras.length; i += 1) {
    const valor = Math.max(-1, Math.min(1, amostras[i]));
    dados.setInt16(44 + i * 2, valor < 0 ? valor * 0x8000 : valor * 0x7fff, true);
  }
  return new Blob([dados], { type: 'audio/wav' });
}

/** Decodifica a gravação do navegador (webm, ogg ou mp4) e devolve WAV mono. */
export async function gravacaoParaWav(gravacao: Blob): Promise<Blob> {
  const contexto = new AudioContext();
  try {
    const decodificado = await contexto.decodeAudioData(await gravacao.arrayBuffer());
    return codificarWav(mixarMono(decodificado), decodificado.sampleRate);
  } finally {
    void contexto.close();
  }
}
