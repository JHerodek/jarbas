import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { comum } from '../i18n/pt-BR/comum';
import { LaunchWizard } from './AgentsPage';

describe('LaunchWizard', () => {
  it('o botão de fechar, que só tem ícone, tem nome acessível', () => {
    const html = renderToStaticMarkup(
      <LaunchWizard templates={[]} onClose={() => undefined} onLaunched={() => undefined} />,
    );
    expect(html).toContain(`aria-label="${comum.fechar}"`);
  });
});
