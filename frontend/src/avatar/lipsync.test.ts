import { describe, expect, it } from 'vitest';
import {
  amplitudeDeBytes,
  AnalisadorFala,
  bocaDaAmplitude,
  lerBoca,
  suavizarBoca,
} from './lipsync';

function ondaSenoide(amplitude: number, tamanho = 256): Uint8Array {
  const bytes = new Uint8Array(tamanho);
  for (let i = 0; i < tamanho; i += 1) {
    const valor = Math.sin((2 * Math.PI * i) / 32) * amplitude;
    bytes[i] = Math.round(128 + valor * 127);
  }
  return bytes;
}

function analisadorFalso(onda: Uint8Array): AnalisadorFala {
  return {
    getByteTimeDomainData(vetor: Uint8Array) {
      vetor.set(onda.subarray(0, vetor.length));
    },
  };
}

describe('lipsync', () => {
  it('silêncio deixa a boca fechada', () => {
    expect(amplitudeDeBytes(new Uint8Array(128).fill(128))).toBe(0);
    expect(bocaDaAmplitude(0)).toBe(0);
  });

  it('fala alta move a boca mais do que fala baixa', () => {
    const baixa = bocaDaAmplitude(amplitudeDeBytes(ondaSenoide(0.1)));
    const alta = bocaDaAmplitude(amplitudeDeBytes(ondaSenoide(0.5)));

    expect(alta).toBeGreaterThan(baixa);
    expect(alta).toBeGreaterThan(0.5);
  });

  it('a abertura nunca passa de 1 nem fica negativa', () => {
    expect(bocaDaAmplitude(10)).toBe(1);
    expect(bocaDaAmplitude(-1)).toBe(0);
    expect(bocaDaAmplitude(Number.NaN)).toBe(0);
  });

  it('a amplitude simulada pelo analisador move mouthOpen', () => {
    const buffer = new Uint8Array(256);
    const silencio = lerBoca(analisadorFalso(new Uint8Array(256).fill(128)), buffer);
    const fala = lerBoca(analisadorFalso(ondaSenoide(0.6)), buffer);

    expect(silencio).toBe(0);
    expect(fala).toBeGreaterThan(0.8);
  });

  it('a suavização aproxima a boca do alvo sem saltar', () => {
    const passo1 = suavizarBoca(0, 1);
    const passo2 = suavizarBoca(passo1, 1);

    expect(passo1).toBeGreaterThan(0);
    expect(passo1).toBeLessThan(1);
    expect(passo2).toBeGreaterThan(passo1);
    expect(passo2).toBeLessThan(1);
  });
});
