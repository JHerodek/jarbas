import { describe, expect, it, vi } from 'vitest';
import { criarUmaPorVez } from './uma-por-vez';

describe('criarUmaPorVez', () => {
  it('ignora a segunda chamada enquanto a primeira não terminou', async () => {
    const aoMudar = vi.fn();
    const executar = criarUmaPorVez(aoMudar);
    let liberar: () => void = () => undefined;
    const acao = vi.fn(() => new Promise<void>((resolve) => (liberar = resolve)));

    const primeira = executar(acao);
    const segunda = await executar(acao);
    liberar();

    expect(segunda).toBe(false);
    expect(await primeira).toBe(true);
    expect(acao).toHaveBeenCalledTimes(1);
    expect(aoMudar.mock.calls).toEqual([[true], [false]]);
  });

  it('libera de novo depois de uma falha', async () => {
    const executar = criarUmaPorVez();

    await expect(executar(() => Promise.reject(new Error('falhou')))).rejects.toThrow('falhou');

    expect(await executar(async () => undefined)).toBe(true);
  });
});
