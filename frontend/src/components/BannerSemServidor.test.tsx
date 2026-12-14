import type { ReactElement, ReactNode } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import { BannerSemServidor } from './BannerSemServidor';

function acharBotao(no: ReactNode): ReactElement<{ onClick?: () => void }> | null {
  if (!no || typeof no !== 'object') return null;
  if (Array.isArray(no)) {
    for (const filho of no) {
      const achado = acharBotao(filho);
      if (achado) return achado;
    }
    return null;
  }
  const el = no as ReactElement<{ children?: ReactNode; onClick?: () => void }>;
  if (el.type === 'button') return el;
  return acharBotao(el.props?.children);
}

describe('BannerSemServidor', () => {
  it('não aparece com o servidor respondendo', () => {
    expect(renderToStaticMarkup(<BannerSemServidor visivel={false} onTentar={() => {}} />)).toBe('');
  });

  it('avisa que o Alfred não está rodando e oferece "Tentar de novo"', () => {
    const html = renderToStaticMarkup(<BannerSemServidor visivel onTentar={() => {}} />);
    expect(html).toContain('O Alfred não está rodando');
    expect(html).toContain('Tentar de novo');
    expect(html).not.toContain('Alterar URL');
  });

  it('o botão chama a nova verificação', () => {
    const onTentar = vi.fn();
    const botao = acharBotao(BannerSemServidor({ visivel: true, onTentar }));
    expect(botao).not.toBeNull();
    botao!.props.onClick!();
    expect(onTentar).toHaveBeenCalledTimes(1);
  });
});
