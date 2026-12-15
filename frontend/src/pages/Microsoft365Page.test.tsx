import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { Microsoft365Page } from './Microsoft365Page';
import { configuracoesAlfred as t } from '../i18n/pt-BR/configuracoes-alfred';

describe('aba Microsoft 365', () => {
  it('mostra o título, a explicação e o botão de entrar', () => {
    const html = renderToStaticMarkup(<Microsoft365Page />);

    expect(html).toContain(t.microsoft365.titulo);
    expect(html).toContain(t.microsoft365.intro);
    expect(html).toContain(t.microsoft365.entrar);
  });
});

describe('aba Microsoft 365: integrações', () => {
  it('traz os interruptores do Outlook e do Teams', () => {
    const html = renderToStaticMarkup(<Microsoft365Page />);
    expect(html).toContain(t.integracoes.outlook_web);
    expect(html).toContain(t.integracoes.teams_web);
  });
});
