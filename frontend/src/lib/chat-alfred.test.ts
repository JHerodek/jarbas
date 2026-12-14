import { afterEach, describe, expect, it, vi } from 'vitest';
import { abrirClaudeAlfred, decidirAcaoAlfred, enviarAoAlfred } from './chat-alfred';

function respostaJson(corpo: unknown, status = 200): Response {
  return new Response(JSON.stringify(corpo), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('cliente do chat do Alfred', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('envia o histórico para /alfred/chat e devolve texto, motor e ações', async () => {
    const fetchFalso = vi.fn(async () =>
      respostaJson({ texto: 'Pronto.', motor: 'nuvem', acoes_pendentes: [] }),
    );
    vi.stubGlobal('fetch', fetchFalso);

    const resposta = await enviarAoAlfred([{ papel: 'user', texto: 'Oi' }]);

    const [url, init] = fetchFalso.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toContain('/alfred/chat');
    expect(init.method).toBe('POST');
    expect(JSON.parse(String(init.body))).toEqual({ mensagens: [{ papel: 'user', texto: 'Oi' }] });
    expect(resposta.texto).toBe('Pronto.');
  });

  it('confirma uma ação pela rota de confirmação', async () => {
    const fetchFalso = vi.fn(async () =>
      respostaJson({ estado: 'confirmada', mensagem: 'Feito.' }),
    );
    vi.stubGlobal('fetch', fetchFalso);

    const decisao = await decidirAcaoAlfred('abc', 'confirmar');

    const [url, init] = fetchFalso.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toContain('/alfred/acoes/abc/confirmar');
    expect(init.method).toBe('POST');
    expect(decisao.mensagem).toBe('Feito.');
  });

  it('mostra a mensagem em pt-BR do servidor quando a rota recusa', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => respostaJson({ detail: 'Pedido de outra origem recusado.' }, 403)),
    );

    await expect(decidirAcaoAlfred('abc', 'confirmar')).rejects.toThrow(
      'Pedido de outra origem recusado.',
    );
  });

  it('abre o Claude pelo atalho, sem motor', async () => {
    const fetchFalso = vi.fn(async () => respostaJson({ mensagem: 'Abri o Claude no navegador.' }));
    vi.stubGlobal('fetch', fetchFalso);

    const r = await abrirClaudeAlfred();

    const [url] = fetchFalso.mock.calls[0] as unknown as [string];
    expect(url).toContain('/alfred/atalhos/abrir-claude');
    expect(r.mensagem).toBe('Abri o Claude no navegador.');
  });
});
