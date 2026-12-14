import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { CartaoAcao } from './CartaoAcao';

const acao = {
  id: 'a1',
  ferramenta: 'responder_email',
  texto: 'Responder para Ana Souza, sobre "Reunião":\n\nPode ser amanhã?',
  estado: 'aguardando',
};

describe('CartaoAcao', () => {
  it('mostra o texto exato da ação e os dois botões', () => {
    const html = renderToStaticMarkup(<CartaoAcao acao={acao} />);

    expect(html).toContain('O Alfred quer:');
    expect(html).toContain('Pode ser amanhã?');
    expect(html).toContain('>Confirmar<');
    expect(html).toContain('>Recusar<');
  });

  it('mostra o resultado quando a ação já foi decidida', () => {
    const html = renderToStaticMarkup(<CartaoAcao acao={{ ...acao, estado: 'recusada' }} />);

    expect(html).not.toContain('>Confirmar<');
    expect(html).toContain('role="status"');
  });
});
