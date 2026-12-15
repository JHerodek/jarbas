import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { Gravador } from './gravador';

let paradas: number;
let gravadores: FalsoGravador[];

class FalsoGravador {
  state = 'inactive';
  mimeType = 'audio/webm';
  ondataavailable: ((e: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  onerror: (() => void) | null = null;
  static falhaAoIniciar = false;
  constructor() {
    gravadores.push(this);
  }
  start() {
    if (FalsoGravador.falhaAoIniciar) throw new Error('falhou');
    this.state = 'recording';
  }
  stop() {
    this.state = 'inactive';
    this.onstop?.();
  }
}

beforeEach(() => {
  paradas = 0;
  gravadores = [];
  FalsoGravador.falhaAoIniciar = false;
  vi.stubGlobal('MediaRecorder', FalsoGravador);
  vi.stubGlobal('navigator', {
    mediaDevices: {
      getUserMedia: vi.fn().mockResolvedValue({
        getTracks: () => [{ stop: () => (paradas += 1) }],
      }),
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Gravador', () => {
  it('grava e solta o microfone ao parar', async () => {
    const g = new Gravador();
    expect(await g.iniciar()).toBe(true);
    expect(g.gravando).toBe(true);

    const blob = await g.parar();

    expect(blob).toBeInstanceOf(Blob);
    expect(paradas).toBe(1);
    expect(g.gravando).toBe(false);
  });

  it('descartar durante a gravação solta o microfone', async () => {
    const g = new Gravador();
    await g.iniciar();

    g.descartar();

    expect(paradas).toBe(1);
    expect(gravadores[0].state).toBe('inactive');
  });

  it('ignora o segundo clique enquanto já grava ou abre', async () => {
    const g = new Gravador();
    const [a, b] = await Promise.all([g.iniciar(), g.iniciar()]);

    expect([a, b]).toEqual([true, false]);
    expect(gravadores).toHaveLength(1);
    expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledTimes(1);
    expect(await g.iniciar()).toBe(false);
  });

  it('solta o microfone quando o gravador falha ao iniciar', async () => {
    FalsoGravador.falhaAoIniciar = true;
    const g = new Gravador();

    await expect(g.iniciar()).rejects.toThrow('falhou');

    expect(paradas).toBe(1);
    expect(g.gravando).toBe(false);
  });

  it('descartado enquanto o navegador pedia o microfone: solta e não grava', async () => {
    const g = new Gravador();
    const pendente = g.iniciar();
    g.descartar();

    expect(await pendente).toBe(false);
    expect(paradas).toBe(1);
    expect(gravadores).toHaveLength(0);
  });

  it('erro do gravador solta o microfone e avisa', async () => {
    const aviso = vi.fn();
    const g = new Gravador(aviso);
    await g.iniciar();

    gravadores[0].onerror?.();

    expect(paradas).toBe(1);
    expect(aviso).toHaveBeenCalledTimes(1);
    expect(g.gravando).toBe(false);
  });

  it('parar sem gravar é recusado', async () => {
    await expect(new Gravador().parar()).rejects.toThrow('Not recording');
  });
});
