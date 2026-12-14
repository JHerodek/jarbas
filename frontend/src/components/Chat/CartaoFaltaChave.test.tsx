import type { ReactElement, ReactNode } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';
import { CartaoFaltaChave, ROTA_CAMPO_CHAVE } from './CartaoFaltaChave';
import { precisaDeChaveGemini, type ConfiguracoesAlfred } from '../../lib/configuracoes-alfred';

type El = ReactElement<{ children?: ReactNode; onClick?: () => void }>;

function acharBotao(no: ReactNode): El | null {
  if (!no || typeof no !== 'object') return null;
  if (Array.isArray(no)) {
    for (const filho of no) {
      const achado = acharBotao(filho);
      if (achado) return achado;
    }
    return null;
  }
  const el = no as El;
  if (el.type === 'button') return el;
  return acharBotao(el.props?.children);
}

const base: ConfiguracoesAlfred = {
  motor_ativo: 'gemini',
  chave_gemini: { mascarada: null, vem_do_ambiente: false, guardada: false },
  pasta_onedrive: null,
  integracoes: {},
};

describe('CartaoFaltaChave', () => {
  it('explica a falta, indica onde gerar a chave gratuita e oferece o botão', () => {
    const html = renderToStaticMarkup(<CartaoFaltaChave onColocarChave={() => {}} />);
    expect(html).toContain('Falta a chave do Gemini');
    expect(html).toContain('Colocar a chave');
    expect(html).toContain('https://aistudio.google.com/apikey');
    expect(html).toContain('gratuita');
  });

  it('o botão chama a navegação para o campo da chave', () => {
    const onColocarChave = vi.fn();
    const botao = acharBotao(CartaoFaltaChave({ onColocarChave }));
    botao!.props.onClick!();
    expect(onColocarChave).toHaveBeenCalledTimes(1);
    expect(ROTA_CAMPO_CHAVE).toBe('/configuracoes-alfred#chave');
  });
});

describe('precisaDeChaveGemini', () => {
  it('é verdadeiro com Gemini e sem chave', () => {
    expect(precisaDeChaveGemini(base)).toBe(true);
  });
  it('é falso com chave guardada, chave do ambiente ou outro motor', () => {
    expect(
      precisaDeChaveGemini({ ...base, chave_gemini: { mascarada: '…abcd', vem_do_ambiente: false, guardada: true } }),
    ).toBe(false);
    expect(
      precisaDeChaveGemini({ ...base, chave_gemini: { mascarada: '…abcd', vem_do_ambiente: true, guardada: false } }),
    ).toBe(false);
    expect(precisaDeChaveGemini({ ...base, motor_ativo: 'foundry' })).toBe(false);
  });
});
