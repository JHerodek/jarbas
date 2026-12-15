import { describe, expect, it, vi } from 'vitest';

const apiFetch = vi.fn();
vi.mock('./api', () => ({ apiFetch: (...args: unknown[]) => apiFetch(...args) }));

import { formatarDiagnostico, lerLog, relatarAoLog } from './diagnostico';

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

describe('relatarAoLog', () => {
  it('manda ao servidor o nome e a mensagem do erro, sem passar de 500 caracteres', () => {
    apiFetch.mockReset();
    apiFetch.mockResolvedValue({ ok: true });
    const erro = new DOMException('Permission denied', 'NotAllowedError');

    relatarAoLog('microfone', erro);

    const [caminho, opcoes] = apiFetch.mock.calls[0] as [string, { body: string }];
    expect(caminho).toBe('/alfred/log/interface');
    expect(JSON.parse(opcoes.body)).toEqual({
      origem: 'microfone',
      mensagem: 'NotAllowedError: Permission denied',
    });

    relatarAoLog('chat', 'x'.repeat(2000));
    const segundo = apiFetch.mock.calls[1] as [string, { body: string }];
    expect(JSON.parse(segundo[1].body).mensagem).toHaveLength(500);
  });

  it('nunca lança, mesmo com o servidor fora, e para depois de 20 relatos', async () => {
    apiFetch.mockReset();
    apiFetch.mockRejectedValue(new Error('sem servidor'));

    for (let i = 0; i < 40; i += 1) relatarAoLog('chat', `erro ${i}`);
    await Promise.resolve();

    // Os 2 relatos do teste anterior já contam: 18 restantes.
    expect(apiFetch).toHaveBeenCalledTimes(18);
  });
});
