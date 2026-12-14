import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { ListaFerramentas, ROTA_CONFIGURACOES } from './ListaFerramentas';
import type { FerramentaAlfred } from '../../lib/ferramentas-api';
import { ferramentas as tx } from '../../i18n/pt-BR/ferramentas';

const base: FerramentaAlfred = {
  nome: 'resumir_emails',
  descricao: 'Resume os e-mails não lidos da caixa de entrada.',
  tipo: 'leitura',
  pede_confirmacao: false,
  integracao: 'outlook_web',
  integracao_ligada: true,
  nota: null,
};

function html(estado: Parameters<typeof ListaFerramentas>[0]['estado']): string {
  return renderToStaticMarkup(<ListaFerramentas estado={estado} aoTentarDeNovo={() => {}} />);
}

describe('ListaFerramentas', () => {
  it('mostra carregando', () => {
    expect(html({ fase: 'carregando' })).toContain(tx.carregando);
  });

  it('mostra o erro com o botão de tentar de novo', () => {
    const saida = html({ fase: 'erro', mensagem: 'Servidor fora do ar' });
    expect(saida).toContain('Servidor fora do ar');
    expect(saida).toContain(tx.tentarDeNovo);
  });

  it('mostra vazio', () => {
    expect(html({ fase: 'pronto', lista: [] })).toContain(tx.vazio);
  });

  it('agrupa leitura e externa, com confirmação só nas que agem fora', () => {
    const saida = html({
      fase: 'pronto',
      lista: [
        base,
        {
          ...base,
          nome: 'enviar_whatsapp',
          descricao: 'Envia uma mensagem de WhatsApp.',
          tipo: 'externa',
          pede_confirmacao: true,
          integracao: 'whatsapp_baileys',
        },
      ],
    });
    expect(saida).toContain(tx.grupos.leitura.titulo);
    expect(saida).toContain(tx.grupos.externa.titulo);
    expect(saida).toContain(tx.pedeConfirmacao);
    expect(saida).toContain(tx.semConfirmacao);
    expect(saida).toContain('Outlook Web');
    expect(saida).toContain('WhatsApp');
  });

  it('avisa e leva a Configurações quando a integração está desligada', () => {
    const saida = html({
      fase: 'pronto',
      lista: [{ ...base, integracao_ligada: false }],
    });
    expect(saida).toContain(tx.integracaoDesligada);
    expect(saida).toContain(tx.ligarEmConfiguracoes);
    expect(saida).toContain(`href="${ROTA_CONFIGURACOES}"`);
  });

  it('não pede para ligar nada quando a integração está ligada ou não existe', () => {
    const saida = html({
      fase: 'pronto',
      lista: [base, { ...base, nome: 'abrir_claude', integracao: null }],
    });
    expect(saida).not.toContain(tx.ligarEmConfiguracoes);
    expect(saida).toContain(tx.semIntegracao);
  });

  it('mostra a nota da ferramenta, como o envio de e-mail desligado', () => {
    const saida = html({
      fase: 'pronto',
      lista: [{ ...base, nota: 'O envio de e-mail está desligado nesta versão.' }],
    });
    expect(saida).toContain('O envio de e-mail está desligado nesta versão.');
  });
});
