import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { openai as t } from '../../i18n/pt-BR/openai';
import { textoEstadoOpenAI, type EstadoOpenAI } from '../../lib/openai-api';
import { PainelOpenAI } from './ChaveOpenAI';

const nada = () => undefined;
const base: EstadoOpenAI = {
  conectada: false,
  mascarada: null,
  vem_do_ambiente: false,
  modelo: null,
};

function painel(estado: EstadoOpenAI | null, chave = '', modelos: string[] | null = null) {
  return renderToStaticMarkup(
    <PainelOpenAI
      estado={estado}
      modelos={modelos}
      aviso={null}
      chave={chave}
      aoDigitar={nada}
      aoSalvar={nada}
      aoRemover={nada}
      aoVerModelos={nada}
      aoEscolherModelo={nada}
    />,
  );
}

describe('PainelOpenAI', () => {
  it('sem chave mostra o campo mascarado, avisa da cobrança à parte e não oferece remover', () => {
    const html = painel(base);
    expect(html).toContain('type="password"');
    expect(html).toContain('cobrada à parte');
    expect(html).toContain(t.semChave);
    expect(html).not.toContain(t.remover);
    expect(html).not.toContain(t.modelo + '</label>');
  });

  it('com chave guardada mostra só os 4 últimos caracteres, remover e o modelo', () => {
    const html = painel({ ...base, conectada: true, mascarada: '••••wxyz', modelo: 'gpt-a' });
    expect(html).toContain('••••wxyz');
    expect(html).toContain(t.remover);
    expect(html).toContain('gpt-a');
  });

  it('chave vinda do ambiente não pode ser removida pela tela', () => {
    const html = painel({
      ...base,
      conectada: true,
      mascarada: '••••wxyz',
      vem_do_ambiente: true,
    });
    expect(html).toContain('OPENAI_API_KEY');
    expect(html).not.toContain(t.remover);
  });

  it('o botão de salvar fica desligado com o campo vazio', () => {
    expect(painel(base, '')).toMatch(/<button[^>]*disabled[^>]*>Salvar chave/);
    expect(painel(base, 'sk-algo')).not.toMatch(/<button[^>]*disabled[^>]*>Salvar chave/);
  });
});

describe('textoEstadoOpenAI', () => {
  it('é vazio antes de carregar', () => {
    expect(textoEstadoOpenAI(null, t)).toBe('');
  });
});
