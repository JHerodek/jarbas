import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { alfredChat } from '../../i18n/pt-BR/alfred-chat';
import { ErroDoChat } from './ErroDoChat';

describe('ErroDoChat', () => {
  it('mostra o motivo como alerta e oferece tentar de novo e fechar', () => {
    const html = renderToStaticMarkup(
      <ErroDoChat
        mensagem="O Google está sobrecarregado (erro 503)."
        aoTentarDeNovo={() => {}}
        aoFechar={() => {}}
      />,
    );

    expect(html).toContain('role="alert"');
    expect(html).toContain('O Google está sobrecarregado (erro 503).');
    expect(html).toContain(alfredChat.tentarDeNovo);
    expect(html).toContain(alfredChat.fecharErro);
  });

  it('sem ação de repetir, só oferece fechar', () => {
    const html = renderToStaticMarkup(
      <ErroDoChat mensagem="Microfone bloqueado." aoFechar={() => {}} />,
    );

    expect(html).toContain('Microfone bloqueado.');
    expect(html).not.toContain(alfredChat.tentarDeNovo);
    expect(html).toContain(alfredChat.fecharErro);
  });
});
