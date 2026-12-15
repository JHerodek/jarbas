import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { PainelPareamentoWhatsApp } from './WhatsAppPage';
import { whatsapp } from '../i18n/pt-BR/whatsapp';

const base = { aviso: whatsapp.aviso, qr: null };

describe('tela de pareamento do WhatsApp', () => {
  it('mostra o aviso de banimento em todos os estados', () => {
    for (const estado of ['desligado', 'desconectado', 'conectado', 'aguardando_qr'] as const) {
      const html = renderToStaticMarkup(
        <PainelPareamentoWhatsApp estado={{ ...base, estado, qr: estado === 'aguardando_qr' ? 'data:image/svg+xml;base64,AA==' : null }} />,
      );
      expect(html).toContain('sua conta pode ser banida');
    }
  });

  it('mostra o QR só quando aguardando pareamento', () => {
    const qr = 'data:image/svg+xml;base64,AA==';
    const html = renderToStaticMarkup(<PainelPareamentoWhatsApp estado={{ ...base, estado: 'aguardando_qr', qr }} />);
    expect(html).toContain(`src="${qr}"`);
    expect(html).toContain(whatsapp.aguardandoQr);
  });

  it('não mostra imagem quando conectado', () => {
    const html = renderToStaticMarkup(<PainelPareamentoWhatsApp estado={{ ...base, estado: 'conectado' }} />);
    expect(html).not.toContain('<img');
    expect(html).toContain(whatsapp.conectado);
  });
});

describe('tela de pareamento do WhatsApp: ligar e erro', () => {
  it('oferece o interruptor para ligar o WhatsApp e explica o estado desligado', () => {
    const html = renderToStaticMarkup(<PainelPareamentoWhatsApp estado={{ ...base, estado: 'desligado' }} />);
    expect(html).toContain('role="switch"');
    expect(html).toContain(whatsapp.desligado);
  });

  it('mostra o motivo da falha que o servidor devolve', () => {
    const html = renderToStaticMarkup(
      <PainelPareamentoWhatsApp estado={{ ...base, estado: 'desligado', erro: 'Não foi possível conectar ao WhatsApp.' }} />,
    );
    expect(html).toContain('Não foi possível conectar ao WhatsApp.');
  });
});
