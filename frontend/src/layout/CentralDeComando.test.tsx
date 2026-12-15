import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter, Route, Routes } from 'react-router';
import { describe, expect, it } from 'vitest';
import { Layout } from '../components/Layout';

function renderizar(rota = '/'): string {
  return renderToStaticMarkup(
    <MemoryRouter initialEntries={[rota]}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<p>conteudo do chat</p>} />
          <Route path="memoria" element={<p>conteudo da memória</p>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

function contar(html: string, trecho: string): number {
  return html.split(trecho).length - 1;
}

describe('central de comando', () => {
  it('mostra os itens do menu e as configurações', () => {
    const html = renderizar();

    for (const destino of ['/', '/agents', '/memoria', '/ferramentas', '/whatsapp', '/microsoft-365', '/dashboard', '/configuracoes-alfred']) {
      expect(contar(html, `href="${destino}"`)).toBeGreaterThanOrEqual(1);
    }
    expect(html).toContain('>Chat<');
    expect(html).toContain('>Agentes<');
    expect(html).toContain('>Memória<');
    expect(html).toContain('>Ferramentas<');
    expect(html).toContain('>WhatsApp<');
    expect(html).toContain('>Microsoft 365<');
    expect(html).toContain('>Telemetria<');
    expect(html).toContain('>Configurações<');
  });

  it('mostra os quatro cartões de telemetria simulada', () => {
    const html = renderizar();

    expect(contar(html, 'data-cartao="')).toBe(4);
    expect(html).toContain('Carga de processamento');
    expect(html).toContain('Vazão de tokens');
    expect(html).toContain('Síntese de voz');
    expect(html).toContain('Ferramentas ativas');
  });

  it('marca o item ativo e renderiza a rota no centro', () => {
    const html = renderizar('/memoria');

    const link = html.match(/<a [^>]*href="\/memoria"[^>]*>/)?.[0] ?? '';
    expect(link).toContain('aria-current="page"');
    expect(html).toContain('conteudo da memória');
  });

  it('mostra o título da central e o status padrão', () => {
    const html = renderizar();

    expect(html).toContain('ALFRED // CENTRAL DE COMANDO');
    expect(html).toContain('LOCAL • ONLINE');
  });
});
