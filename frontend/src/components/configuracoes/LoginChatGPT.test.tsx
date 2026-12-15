import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { chatgpt as t } from '../../i18n/pt-BR/chatgpt';
import { textoEstadoChatGPT, type EstadoChatGPT } from '../../lib/chatgpt-api';
import { PainelChatGPT } from './LoginChatGPT';

const nada = () => undefined;
const base: EstadoChatGPT = {
  estado: 'nao_iniciado',
  mensagem: '',
  conectado: false,
  email: null,
  modelo: null,
};

function painel(estado: EstadoChatGPT | null, modelos: string[] | null = null) {
  return renderToStaticMarkup(
    <PainelChatGPT
      estado={estado}
      modelos={modelos}
      aviso={null}
      aoEntrar={nada}
      aoSair={nada}
      aoVerModelos={nada}
      aoEscolherModelo={nada}
    />,
  );
}

describe('PainelChatGPT', () => {
  it('sem login mostra o botão de entrar e avisa que é preview e que o uso vem do plano', () => {
    const html = painel(base);
    expect(html).toContain(t.entrar);
    expect(html).toContain(t.preview);
    expect(html).toContain('descontado do seu plano');
    expect(html).not.toContain(t.sair);
  });

  it('conectado mostra o e-mail, sair e a escolha do modelo', () => {
    const html = painel({ ...base, estado: 'conectado', conectado: true, email: 'a@b.com' }, [
      'modelo-a',
      'modelo-b',
    ]);
    expect(html).toContain('Conectado como a@b.com.');
    expect(html).toContain(t.sair);
    expect(html).toContain(t.entrarDeNovo);
    expect(html).toContain('modelo-b');
  });

  it('bloqueia o botão enquanto espera o navegador', () => {
    const html = painel({ ...base, estado: 'aguardando' });
    expect(html).toContain(t.aguardando);
    expect(html).toMatch(/<button[^>]*disabled/);
  });
});

describe('textoEstadoChatGPT', () => {
  it('mostra a mensagem do erro quando o login falhou', () => {
    expect(
      textoEstadoChatGPT({ ...base, estado: 'erro', mensagem: 'Você não autorizou.' }, t),
    ).toBe('Você não autorizou.');
  });

  it('sem estado devolve vazio e sem conta devolve o texto padrão', () => {
    expect(textoEstadoChatGPT(null, t)).toBe('');
    expect(textoEstadoChatGPT(base, t)).toBe(t.semLogin);
  });
});
