import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { configuracoesAlfred as t } from '../../i18n/pt-BR/configuracoes-alfred';
import { pastaAposCarregar, textoEstadoM365 } from './ConfiguracoesAlfred';

describe('textoEstadoM365', () => {
  it('fica vazio antes de qualquer login', () => {
    expect(textoEstadoM365(null)).toBe('');
    expect(textoEstadoM365({ estado: 'nao_iniciado', mensagem: '' })).toBe('');
  });

  it('avisa que o Alfred não guarda a senha enquanto espera', () => {
    expect(textoEstadoM365({ estado: 'aguardando', mensagem: '' })).toBe(t.microsoft365.aguardando);
    expect(textoEstadoM365({ estado: 'aguardando', mensagem: '' })).toContain('não guarda');
  });

  it('mostra a mensagem de erro vinda do servidor', () => {
    expect(
      textoEstadoM365({ estado: 'erro', mensagem: 'O tempo para entrar na conta acabou.' }),
    ).toBe('O tempo para entrar na conta acabou.');
  });
});

describe('textos da tela', () => {
  it('não tem texto em inglês nos rótulos principais', () => {
    expect(t.titulo).toBe('Configurações do Alfred');
    expect(t.chave.ajuda).toContain('neste computador');
  });
});

describe('ConfiguracoesAlfredPage', () => {
  it('mostra o estado de carregamento antes da primeira leitura', async () => {
    const { ConfiguracoesAlfredPage } = await import('./ConfiguracoesAlfred');
    const html = renderToStaticMarkup(<ConfiguracoesAlfredPage />);
    expect(html).toContain(t.carregando);
  });
});

describe('pastaAposCarregar', () => {
  it('mantém o texto digitado ao recarregar por outra ação', () => {
    expect(pastaAposCarregar('C:\\antiga', 'C:\\nova', false)).toBe('C:\\nova');
  });

  it('usa a pasta salva na primeira carga e depois de salvar a pasta', () => {
    expect(pastaAposCarregar('C:\\salva', '', true)).toBe('C:\\salva');
  });
});
