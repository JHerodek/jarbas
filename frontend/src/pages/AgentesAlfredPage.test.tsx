import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import fonteDoApp from '../App.tsx?raw';
import { AgentesAlfredPage } from './AgentesAlfredPage';
import { agentes } from '../i18n/pt-BR/ferramentas';
import { automacoes } from '../i18n/pt-BR/automacoes';

describe('AgentesAlfredPage', () => {
  it('mostra o título dos Agentes e o painel de automações do Alfred', () => {
    const saida = renderToStaticMarkup(<AgentesAlfredPage />);
    expect(saida).toContain(agentes.titulo);
    expect(saida).toContain(automacoes.titulo);
  });

  it('a rota /agents usa a página do Alfred, não o gerenciador do OpenJarvis', () => {
    expect(fonteDoApp).toContain('<AgentesAlfredPage />');
    expect(fonteDoApp).not.toContain('<AgentsPage />');
  });
});
