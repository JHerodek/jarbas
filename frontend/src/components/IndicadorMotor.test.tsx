import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { IndicadorMotor, rotuloMotor } from './IndicadorMotor';

describe('rotuloMotor', () => {
  it('mostra o motor em nuvem quando a nuvem está no ar', () => {
    expect(rotuloMotor({ motor: 'nuvem', modelo_local: 'qwen3-4b', nuvem_online: true })).toBe(
      'Gemini (online)',
    );
  });

  it('mostra o local quando o Foundry respondeu', () => {
    expect(rotuloMotor({ motor: 'foundry', modelo_local: 'qwen3-4b', nuvem_online: false })).toBe(
      'Local (offline)',
    );
  });

  it('avisa quando nenhum motor está disponível', () => {
    expect(rotuloMotor({ motor: null, modelo_local: 'qwen3-4b', nuvem_online: false })).toBe(
      'Sem motor disponível',
    );
  });

  it('mostra verificando antes da primeira leitura', () => {
    expect(rotuloMotor(null)).toBe('Motor: verificando…');
  });
});

describe('IndicadorMotor', () => {
  it('renderiza o chip com o aviso de privacidade do Gemini gratuito', () => {
    const html = renderToStaticMarkup(<IndicadorMotor />);
    expect(html).toContain('data-motor');
    expect(html).toContain('Motor: verificando…');
    expect(html).toContain('title="O Gemini gratuito pode usar os dados');
  });
});

describe('rotuloMotor logo depois de trocar o motor', () => {
  it('mostra Local quando o local foi escolhido e ainda não houve resposta', () => {
    expect(
      rotuloMotor({
        motor: null,
        modelo_local: 'qwen3-4b',
        nuvem_online: true,
        preferido: 'foundry',
      }),
    ).toBe('Local (offline)');
  });
});
