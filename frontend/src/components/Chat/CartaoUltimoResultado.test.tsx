import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { CartaoResultado } from './CartaoUltimoResultado';
import { ultimoResultado, type Automacao } from '../../lib/automacoes-api';

const base: Automacao = {
  id: 'a1',
  nome: 'Briefing diário',
  funcao: 'briefing_diario',
  horario: '07:30',
  dias: 'todos',
  ativa: true,
  proxima_execucao: null,
  ultima_execucao: '2026-12-14T07:30:00-03:00',
  ultimo_erro: null,
  ultimo_resultado: 'Bom dia.',
};

describe('CartaoResultado', () => {
  it('mostra o nome da automação e o texto do resultado', () => {
    const html = renderToStaticMarkup(<CartaoResultado automacao={base} />);
    expect(html).toContain('Resultado da automação');
    expect(html).toContain('Briefing diário');
    expect(html).toContain('Bom dia.');
  });

  it('escapa HTML que venha no resultado', () => {
    const html = renderToStaticMarkup(
      <CartaoResultado automacao={{ ...base, ultimo_resultado: '<img src=x onerror=alert(1)>' }} />,
    );
    expect(html).not.toContain('<img');
    expect(html).toContain('&lt;img');
  });
});

describe('ultimoResultado', () => {
  it('escolhe a automação com execução mais recente entre as que têm resultado', () => {
    const antiga = { ...base, id: 'a2', ultima_execucao: '2026-12-13T07:30:00-03:00' };
    const sem = { ...base, id: 'a3', ultimo_resultado: null, ultima_execucao: '2026-12-15T00:00:00-03:00' };
    expect(ultimoResultado([antiga, base, sem])?.id).toBe('a1');
  });

  it('devolve undefined quando nenhuma automação rodou', () => {
    expect(ultimoResultado([{ ...base, ultimo_resultado: null }])).toBeUndefined();
  });
});
