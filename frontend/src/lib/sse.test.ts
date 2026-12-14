import { afterEach, describe, expect, it, vi } from 'vitest';
import { streamChat } from './sse';

afterEach(() => vi.unstubAllGlobals());

async function erroDe(resposta: Response): Promise<string> {
  vi.stubGlobal('localStorage', { getItem: () => null });
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(resposta));
  try {
    for await (const _ of streamChat({ model: 'm', messages: [], stream: true })) {
      void _;
    }
  } catch (e) {
    return (e as Error).message;
  }
  return '';
}

describe('streamChat: erros do servidor', () => {
  it('mostra o detail em pt-BR devolvido pelo servidor', async () => {
    const r = new Response(JSON.stringify({ detail: 'Não há motor disponível agora' }), { status: 503 });
    expect(await erroDe(r)).toBe('Não há motor disponível agora');
  });

  it('sem detail, usa uma mensagem genérica em pt-BR com o código', async () => {
    const msg = await erroDe(new Response('Internal Server Error', { status: 500 }));
    expect(msg).toContain('500');
    expect(msg).toContain('Tente de novo');
  });
});
