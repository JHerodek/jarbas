import { afterEach, describe, expect, it, vi } from 'vitest';
import { iniciarBocaDoAudio } from './lipsyncAudio';

describe('iniciarBocaDoAudio', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('sem Web Audio, a boca fica fechada e parar não quebra', () => {
    vi.stubGlobal('AudioContext', undefined);
    const aberturas: number[] = [];

    const parar = iniciarBocaDoAudio({} as HTMLAudioElement, (a) => aberturas.push(a));
    parar();

    expect(aberturas).toEqual([0]);
  });

  it('fecha a boca ao parar a leitura', () => {
    const fechar = vi.fn();
    class ContextoFalso {
      destination = {};
      createAnalyser() {
        return { fftSize: 0, connect: vi.fn(), getByteTimeDomainData: vi.fn() };
      }
      createMediaElementSource() {
        return { connect: vi.fn() };
      }
      close() {
        fechar();
        return Promise.resolve();
      }
    }
    vi.stubGlobal('AudioContext', ContextoFalso);
    vi.stubGlobal('requestAnimationFrame', () => 1);
    vi.stubGlobal('cancelAnimationFrame', vi.fn());
    const aberturas: number[] = [];

    const parar = iniciarBocaDoAudio({} as HTMLAudioElement, (a) => aberturas.push(a));
    parar();

    expect(aberturas[aberturas.length - 1]).toBe(0);
    expect(fechar).toHaveBeenCalledTimes(1);
  });
});
