import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { IndicadorVisual } from './IndicadorEscuta';
import { useEscutaStore } from '../lib/escutaStore';

describe('escuta por nome', () => {
  it('nasce desligada e sem indicador', () => {
    expect(useEscutaStore.getState().ligada).toBe(false);
    expect(
      renderToStaticMarkup(<IndicadorVisual ligada={false} estado="desligada" erro={null} />),
    ).toBe('');
  });

  it('mostra o indicador fixo enquanto ligada', () => {
    const html = renderToStaticMarkup(<IndicadorVisual ligada estado="ouvindo" erro={null} />);
    expect(html).toContain('role="status"');
    expect(html).toContain('Ouvindo: diga “Alfred”');
  });

  it('mostra o erro do microfone', () => {
    const html = renderToStaticMarkup(
      <IndicadorVisual ligada estado="erro" erro="Sem microfone." />,
    );
    expect(html).toContain('role="alert"');
    expect(html).toContain('Sem microfone.');
  });
});
