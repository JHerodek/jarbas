import { useEffect, useState } from 'react';
import { openai as t } from '../../i18n/pt-BR/openai';
import {
  lerEstadoOpenAI,
  lerModelosOpenAI,
  removerChaveOpenAI,
  salvarChaveOpenAI,
  salvarModeloOpenAI,
  textoEstadoOpenAI,
  type EstadoOpenAI,
} from '../../lib/openai-api';
import { mensagemDeErro } from '../../lib/configuracoes-alfred';

interface PainelProps {
  estado: EstadoOpenAI | null;
  modelos: string[] | null;
  aviso: string | null;
  chave: string;
  aoDigitar: (valor: string) => void;
  aoSalvar: () => void;
  aoRemover: () => void;
  aoVerModelos: () => void;
  aoEscolherModelo: (modelo: string) => void;
}

/** Parte visual do painel (sem rede), para poder ser testada. */
export function PainelOpenAI({
  estado,
  modelos,
  aviso,
  chave,
  aoDigitar,
  aoSalvar,
  aoRemover,
  aoVerModelos,
  aoEscolherModelo,
}: PainelProps) {
  const conectada = estado?.conectada === true;
  const guardada = conectada && estado?.vem_do_ambiente !== true;
  return (
    <section aria-labelledby="sec-openai" className="flex flex-col gap-2">
      <h2 id="sec-openai" className="font-medium">
        {t.secao}
      </h2>
      <p className="text-sm">{t.explicacao}</p>
      <p className="text-xs text-[var(--color-text-tertiary)]">{t.privacidade}</p>
      <p role="status" className="text-sm">
        {textoEstadoOpenAI(estado, t)}
      </p>
      {aviso && (
        <p role="alert" className="text-sm">
          {aviso}
        </p>
      )}
      <label className="flex flex-col gap-1 text-sm">
        {t.campo}
        <input
          type="password"
          autoComplete="off"
          value={chave}
          onChange={(e) => aoDigitar(e.target.value)}
          className="rounded-md border border-[var(--color-border)] bg-transparent p-2"
        />
      </label>
      <div className="flex gap-2">
        <button
          type="button"
          disabled={chave.trim() === ''}
          onClick={aoSalvar}
          className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
        >
          {t.salvar}
        </button>
        {guardada && (
          <button
            type="button"
            onClick={aoRemover}
            className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
          >
            {t.remover}
          </button>
        )}
      </div>
      {conectada && (
        <div className="flex flex-col gap-1 text-sm">
          <label className="flex flex-col gap-1">
            {t.modelo}
            <select
              value={estado?.modelo ?? ''}
              onFocus={modelos === null ? aoVerModelos : undefined}
              onChange={(e) => aoEscolherModelo(e.target.value)}
              className="rounded-md border border-[var(--color-border)] bg-transparent p-2"
            >
              <option value="">{estado?.modelo ?? t.carregarModelos}</option>
              {(modelos ?? []).map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </label>
          <p className="text-xs text-[var(--color-text-tertiary)]">{t.modeloAjuda}</p>
          <p className="text-xs text-[var(--color-text-tertiary)]">{t.motorAviso}</p>
        </div>
      )}
    </section>
  );
}

/** Seção "OpenAI (chave de API)" das Configurações: guarda a chave e escolhe o modelo. */
export function ChaveOpenAI() {
  const [estado, setEstado] = useState<EstadoOpenAI | null>(null);
  const [modelos, setModelos] = useState<string[] | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [chave, setChave] = useState('');

  const atualizar = async () => {
    try {
      setEstado(await lerEstadoOpenAI());
    } catch {
      setAviso(t.erroGenerico);
    }
  };

  useEffect(() => {
    void atualizar();
  }, []);

  return (
    <PainelOpenAI
      estado={estado}
      modelos={modelos}
      aviso={aviso}
      chave={chave}
      aoDigitar={setChave}
      aoSalvar={async () => {
        setAviso(null);
        try {
          const res = await salvarChaveOpenAI(chave);
          if (res.ok) {
            setChave('');
            setModelos(null);
            setAviso((await res.json()).mensagem);
            await atualizar();
          } else {
            setAviso(await mensagemDeErro(res, t.erroGenerico));
          }
        } catch {
          setAviso(t.erroGenerico);
        }
      }}
      aoRemover={async () => {
        setAviso(null);
        setModelos(null);
        try {
          const res = await removerChaveOpenAI();
          if (!res.ok) setAviso(await mensagemDeErro(res, t.erroGenerico));
          await atualizar();
        } catch {
          setAviso(t.erroGenerico);
        }
      }}
      aoVerModelos={async () => {
        try {
          setModelos((await lerModelosOpenAI()).modelos);
        } catch {
          setAviso(t.falhaModelos);
        }
      }}
      aoEscolherModelo={async (modelo) => {
        if (!modelo) return;
        try {
          const res = await salvarModeloOpenAI(modelo);
          if (res.ok) {
            setAviso(t.modeloSalvo);
            await atualizar();
          } else {
            setAviso(await mensagemDeErro(res, t.erroGenerico));
          }
        } catch {
          setAviso(t.erroGenerico);
        }
      }}
    />
  );
}
