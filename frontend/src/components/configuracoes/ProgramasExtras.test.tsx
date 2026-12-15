import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { programasExtras as t } from '../../i18n/pt-BR/programas';
import { limparLinhas, tirarLinha, trocarLinha } from '../../lib/programas-api';
import { ListaProgramasExtras } from './ProgramasExtras';

const nada = () => undefined;

describe('ListaProgramasExtras', () => {
  it('avisa quando não há programa extra', () => {
    const html = renderToStaticMarkup(
      <ListaProgramasExtras linhas={[]} aoTrocar={nada} aoRemover={nada} />,
    );
    expect(html).toContain(t.vazio);
  });

  it('mostra nome e caminho de cada programa, com botão de remover', () => {
    const html = renderToStaticMarkup(
      <ListaProgramasExtras
        linhas={[{ nome: 'App', caminho: 'C:\\App\\app.exe' }]}
        aoTrocar={nada}
        aoRemover={nada}
      />,
    );
    expect(html).toContain('App');
    expect(html).toContain('C:\\App\\app.exe');
    expect(html).toContain(t.remover);
  });
});

describe('edição das linhas', () => {
  it('troca só o campo pedido, sem mudar a lista original', () => {
    const original = [{ nome: 'A', caminho: 'x' }];
    expect(trocarLinha(original, 0, 'nome', 'B')).toEqual([{ nome: 'B', caminho: 'x' }]);
    expect(original[0]?.nome).toBe('A');
  });

  it('tira a linha pelo índice', () => {
    const lista = [
      { nome: 'A', caminho: '1' },
      { nome: 'B', caminho: '2' },
    ];
    expect(tirarLinha(lista, 0)).toEqual([{ nome: 'B', caminho: '2' }]);
  });

  it('descarta linhas vazias e apara espaços antes de salvar', () => {
    expect(
      limparLinhas([
        { nome: '  ', caminho: '' },
        { nome: ' App ', caminho: ' C:\\a.exe ' },
      ]),
    ).toEqual([{ nome: 'App', caminho: 'C:\\a.exe' }]);
  });
});
