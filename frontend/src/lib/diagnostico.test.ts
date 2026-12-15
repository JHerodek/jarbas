import { describe, expect, it, vi } from 'vitest';

const apiFetch = vi.fn();
vi.mock('./api', () => ({ apiFetch: (...args: unknown[]) => apiFetch(...args) }));

import { formatarDiagnostico, lerLog } from './diagnostico';

describe('formatarDiagnostico', () => {
  it('marca OK, FALHOU e OPCIONAL, uma linha por verificação', () => {
    const texto = formatarDiagnostico([
      { id: 'a', titulo: 'Conexão', ok: true, detalhe: 'tudo certo.' },
      { id: 'b', titulo: 'Chave', ok: false, detalhe: 'recusada.' },
      { id: 'c', titulo: 'Foundry', ok: null, detalhe: 'não encontrado.' },
    ]);

    expect(texto.split('\n')).toEqual([
      '[OK] Conexão: tudo certo.',
      '[FALHOU] Chave: recusada.',
      '[OPCIONAL] Foundry: não encontrado.',
    ]);
  });
});

describe('lerLog', () => {
  it('devolve o texto do log do servidor', async () => {
    apiFetch.mockResolvedValue({ ok: true, text: () => Promise.resolve('linha 1\nlinha 2') });

    expect(await lerLog()).toBe('linha 1\nlinha 2');
    expect(apiFetch).toHaveBeenCalledWith('/alfred/log');
  });

  it('falha quando o servidor recusa', async () => {
    apiFetch.mockResolvedValue({ ok: false, status: 403 });

    await expect(lerLog()).rejects.toThrow('HTTP 403');
  });
});
