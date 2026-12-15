import { useEffect, useState } from 'react';
import { programasExtras as t } from '../../i18n/pt-BR/programas';
import {
  MAXIMO_PROGRAMAS,
  lerProgramasExtras,
  limparLinhas,
  salvarProgramasExtras,
  tirarLinha,
  trocarLinha,
  type ProgramaExtra,
} from '../../lib/programas-api';

const CAMPO = 'rounded-md border border-[var(--color-border)] bg-transparent p-2';

interface ListaProps {
  linhas: readonly ProgramaExtra[];
  aoTrocar: (indice: number, campo: keyof ProgramaExtra, valor: string) => void;
  aoRemover: (indice: number) => void;
}

/** Linhas editáveis (só apresentação; o estado fica em `ProgramasExtras`). */
export function ListaProgramasExtras({ linhas, aoTrocar, aoRemover }: ListaProps) {
  if (linhas.length === 0) return <p className="text-sm">{t.vazio}</p>;
  return (
    <ul className="flex flex-col gap-3">
      {linhas.map((linha, i) => (
        <li key={i} className="flex flex-col gap-2 sm:flex-row sm:items-end">
          <label className="flex flex-1 flex-col gap-1 text-sm">
            {t.nome}
            <input
              value={linha.nome}
              maxLength={40}
              onChange={(e) => aoTrocar(i, 'nome', e.target.value)}
              className={CAMPO}
            />
          </label>
          <label className="flex flex-[2] flex-col gap-1 text-sm">
            {t.caminho}
            <input
              value={linha.caminho}
              placeholder={t.exemploCaminho}
              onChange={(e) => aoTrocar(i, 'caminho', e.target.value)}
              className={CAMPO}
            />
          </label>
          <button
            type="button"
            onClick={() => aoRemover(i)}
            className="rounded-md border border-[var(--color-border)] px-3 py-2 text-sm"
          >
            {t.remover}
          </button>
        </li>
      ))}
    </ul>
  );
}

/** Seção de Configurações: programas que o Alfred pode abrir além dos instalados. */
export function ProgramasExtras() {
  const [linhas, setLinhas] = useState<ProgramaExtra[] | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  useEffect(() => {
    lerProgramasExtras()
      .then(setLinhas)
      .catch(() => {
        setLinhas([]);
        setAviso(t.falhaCarregar);
      });
  }, []);

  if (linhas === null) return null;

  const salvar = async () => {
    setAviso(null);
    const limpas = limparLinhas(linhas);
    try {
      const erro = await salvarProgramasExtras(limpas, t.falhaSalvar);
      if (erro) {
        setAviso(erro);
        return;
      }
      setLinhas(limpas);
      setAviso(t.salvo);
    } catch {
      setAviso(t.falhaSalvar);
    }
  };

  return (
    <section aria-labelledby="sec-programas" className="flex flex-col gap-2">
      <h2 id="sec-programas" className="font-medium">
        {t.titulo}
      </h2>
      <p className="text-xs text-[var(--color-text-tertiary)]">{t.ajuda}</p>
      <ListaProgramasExtras
        linhas={linhas}
        aoTrocar={(i, campo, valor) => setLinhas(trocarLinha(linhas, i, campo, valor))}
        aoRemover={(i) => setLinhas(tirarLinha(linhas, i))}
      />
      {aviso && (
        <p role="status" className="text-sm">
          {aviso}
        </p>
      )}
      {linhas.length >= MAXIMO_PROGRAMAS && <p className="text-sm">{t.limite}</p>}
      <div className="flex gap-2">
        <button
          type="button"
          disabled={linhas.length >= MAXIMO_PROGRAMAS}
          onClick={() => setLinhas([...linhas, { nome: '', caminho: '' }])}
          className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
        >
          {t.adicionar}
        </button>
        <button
          type="button"
          onClick={() => void salvar()}
          className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
        >
          {t.salvar}
        </button>
      </div>
    </section>
  );
}
