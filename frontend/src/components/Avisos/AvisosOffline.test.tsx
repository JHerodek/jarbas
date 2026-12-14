import { describe, expect, it } from 'vitest';
import { entregarAvisos, INTERVALO_AVISOS_MS } from './AvisosOffline';

describe('entregarAvisos', () => {
  it('mostra cada aviso na ordem em que chegou', async () => {
    const mostrados: string[] = [];
    const total = await entregarAvisos(
      async () => ['Primeiro pedido pronto.', 'Segundo pedido pronto.'],
      (texto) => mostrados.push(texto),
    );
    expect(total).toBe(2);
    expect(mostrados).toEqual(['Primeiro pedido pronto.', 'Segundo pedido pronto.']);
  });

  it('não mostra nada quando não há aviso', async () => {
    const mostrados: string[] = [];
    const total = await entregarAvisos(async () => [], (texto) => mostrados.push(texto));
    expect(total).toBe(0);
    expect(mostrados).toEqual([]);
  });

  it('falha de rede não derruba a interface e não mostra nada', async () => {
    const mostrados: string[] = [];
    const total = await entregarAvisos(
      async () => {
        throw new Error('sem rede');
      },
      (texto) => mostrados.push(texto),
    );
    expect(total).toBe(0);
    expect(mostrados).toEqual([]);
  });

  it('consulta a cada 60 segundos, igual à fila no backend', () => {
    expect(INTERVALO_AVISOS_MS).toBe(60_000);
  });
});
