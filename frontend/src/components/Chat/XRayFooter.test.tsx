import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { XRayFooter } from './XRayFooter';
import { telemetriaDoMotor } from '../../lib/rotulo-motor';

describe('XRayFooter: rótulo do motor', () => {
  it('mostra Gemini (online) e o aviso de privacidade na resposta da nuvem', () => {
    const html = renderToStaticMarkup(<XRayFooter telemetry={telemetriaDoMotor('nuvem')} />);
    expect(html).toContain('Gemini (online)');
    expect(html).toContain('O Gemini gratuito pode usar os dados enviados para melhorar produtos.');
  });

  it('mostra Local (offline) e nenhum aviso quando o Foundry respondeu', () => {
    const html = renderToStaticMarkup(<XRayFooter telemetry={telemetriaDoMotor('foundry')} />);
    expect(html).toContain('Local (offline)');
    expect(html).not.toContain('Gemini gratuito');
  });
});
