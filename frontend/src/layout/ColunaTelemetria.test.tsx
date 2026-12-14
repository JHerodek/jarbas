import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { CartoesTelemetria, INTERVALO_TELEMETRIA_MS, montarCartoes } from './ColunaTelemetria';
import type { SnapshotTelemetria } from '../lib/telemetria-api';

const foto: SnapshotTelemetria = {
  cpu_percentual: 37.6,
  ram_percentual: 61.2,
  ram_usada_mb: 9000.5,
  ram_total_mb: 16000,
  temperatura_c: null,
  motor: 'modelo',
  tokens_por_segundo: 12.5,
  latencia_primeiro_token_ms: 480,
  ferramentas_em_uso: ['resumir_emails'],
};

const porId = (cartoes: ReturnType<typeof montarCartoes>, id: string) =>
  cartoes.find((c) => c.id === id)!;

describe('montarCartoes', () => {
  it('mostra CPU, RAM, vazão, latência e ferramentas da rota', () => {
    const cartoes = montarCartoes(foto, true);

    expect(porId(cartoes, 'carga').valor).toBe('38%');
    expect(porId(cartoes, 'carga').detalhe).toBe('RAM 61% · 9000.5 de 16000 MB');
    expect(porId(cartoes, 'vazao').valor).toBe('12.5 tok/s');
    expect(porId(cartoes, 'vazao').detalhe).toBe('resposta do motor em 480 ms');
    expect(porId(cartoes, 'voz').valor).toBe('Pronta');
    expect(porId(cartoes, 'ferramentas').valor).toBe('1 ativas');
    expect(porId(cartoes, 'ferramentas').detalhe).toBe('resumir_emails');
  });

  it('usa traço antes da primeira leitura, sem inventar número', () => {
    const cartoes = montarCartoes(null, null);

    expect(porId(cartoes, 'carga').valor).toBe('—');
    expect(porId(cartoes, 'vazao').valor).toBe('—');
    expect(porId(cartoes, 'voz').valor).toBe('—');
  });

  it('sem resposta no chat, a vazão diz que ainda não há resposta', () => {
    const cartoes = montarCartoes({ ...foto, tokens_por_segundo: null, latencia_primeiro_token_ms: null }, false);

    expect(porId(cartoes, 'vazao').valor).toBe('—');
    expect(porId(cartoes, 'vazao').detalhe).toBe('Nenhuma resposta ainda');
    expect(porId(cartoes, 'voz').valor).toBe('Indisponível');
  });

  it('sem ferramenta em uso, o cartão diz que nenhuma está ativa', () => {
    const cartoes = montarCartoes({ ...foto, ferramentas_em_uso: [] }, true);

    expect(porId(cartoes, 'ferramentas').valor).toBe('0 ativas');
    expect(porId(cartoes, 'ferramentas').detalhe).toBe('nenhuma em uso');
  });
});

describe('CartoesTelemetria', () => {
  it('renderiza o título e um cartão por indicador, com o rótulo de medição real', () => {
    const html = renderToStaticMarkup(<CartoesTelemetria cartoes={montarCartoes(foto, true)} />);

    expect(html).toContain('TELEMETRIA');
    expect(html).not.toContain('SIMULADA');
    expect(html).toContain('Medido neste computador');
    expect(html).toContain('12.5 tok/s');
    expect(html).toContain('data-cartao="vazao"');
  });
});

describe('ColunaTelemetria', () => {
  it('atualiza a cada 2 segundos', () => {
    expect(INTERVALO_TELEMETRIA_MS).toBe(2000);
  });
});
