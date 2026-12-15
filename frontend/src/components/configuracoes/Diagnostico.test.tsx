import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { configuracoesAlfred as t } from '../../i18n/pt-BR/configuracoes-alfred';
import { Diagnostico } from './Diagnostico';

describe('Diagnostico', () => {
  it('oferece baixar e copiar o log sem precisar rodar o teste antes', () => {
    const html = renderToStaticMarkup(<Diagnostico />);

    expect(html).toContain(t.diagnostico.baixarLog);
    expect(html).toContain(t.diagnostico.copiarLog);
    expect(html).toContain(t.diagnostico.ajudaLog);
  });
});
