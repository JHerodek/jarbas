import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { NeuralAvatar } from './NeuralAvatar';

describe('NeuralAvatar', () => {
  it('renderiza um canvas acessível com o rótulo do avatar', () => {
    const html = renderToStaticMarkup(<NeuralAvatar estado="falando" mouthOpen={0.6} />);
    expect(html).toContain('<canvas');
    expect(html).toContain('aria-label="Avatar do Alfred"');
  });
});
