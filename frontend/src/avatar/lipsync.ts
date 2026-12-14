/**
 * Movimento da boca do avatar pela amplitude da fala (F6-T06).
 *
 * O áudio da fala toca no navegador; um AnalyserNode (Web Audio) lê a forma de onda e
 * entrega a amplitude. Aqui ela vira `mouthOpen` (0 a 1), suavizada para a boca não tremer.
 * Funções puras, sem DOM, para testar sem navegador.
 */

export const GANHO_BOCA = 3;
export const FATOR_SUAVIZACAO = 0.5;

/** Visão mínima de um AnalyserNode: só a leitura da forma de onda em bytes (0 a 255). */
export interface AnalisadorFala {
  getByteTimeDomainData(vetor: Uint8Array): void;
}

/** Valor RMS (0 a 1) de uma forma de onda em bytes centrada em 128. */
export function amplitudeDeBytes(bytes: ArrayLike<number>): number {
  if (bytes.length === 0) return 0;
  let soma = 0;
  for (let i = 0; i < bytes.length; i += 1) {
    const centrado = (bytes[i] - 128) / 128;
    soma += centrado * centrado;
  }
  return Math.sqrt(soma / bytes.length);
}

/** Abertura da boca (0 a 1) para uma amplitude RMS, com ganho para a voz normal. */
export function bocaDaAmplitude(amplitude: number): number {
  if (!Number.isFinite(amplitude) || amplitude <= 0) return 0;
  return Math.min(1, amplitude * GANHO_BOCA);
}

/** Aproxima a boca atual do alvo a cada quadro, sem saltos. */
export function suavizarBoca(atual: number, alvo: number, fator = FATOR_SUAVIZACAO): number {
  return atual + (alvo - atual) * fator;
}

/** Lê o analisador e devolve a abertura da boca para este quadro. */
export function lerBoca(analisador: AnalisadorFala, buffer: Uint8Array): number {
  analisador.getByteTimeDomainData(buffer);
  return bocaDaAmplitude(amplitudeDeBytes(buffer));
}
