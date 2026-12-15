import { useEffect, useState } from 'react';
import { InterruptorIntegracao } from '../components/configuracoes/InterruptorIntegracao';
import { textoEstadoM365 } from '../components/configuracoes/ConfiguracoesAlfred';
import { configuracoesAlfred as t } from '../i18n/pt-BR/configuracoes-alfred';
import {
  entrarMicrosoft365,
  lerEstadoM365,
  mensagemDeErro,
  type EstadoM365,
} from '../lib/configuracoes-alfred';

/** Aba Microsoft 365: login único do Outlook e do Teams (a senha só vai à janela da Microsoft). */
export function Microsoft365Page() {
  const [estado, setEstado] = useState<EstadoM365 | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    void lerEstadoM365()
      .then(setEstado)
      .catch(() => setEstado(null));
  }, []);

  // Enquanto a janela do Microsoft 365 está aberta, confere o estado a cada 2 s.
  useEffect(() => {
    if (estado?.estado !== 'aguardando') return undefined;
    const intervalo = setInterval(() => {
      void lerEstadoM365()
        .then(setEstado)
        .catch(() => undefined);
    }, 2000);
    return () => clearInterval(intervalo);
  }, [estado?.estado]);

  const entrar = async () => {
    setErro(null);
    try {
      const res = await entrarMicrosoft365();
      if (res.ok) setEstado(await res.json());
      else setErro(await mensagemDeErro(res, t.microsoft365.erro));
    } catch {
      setErro(t.microsoft365.erro);
    }
  };

  return (
    <div className="flex flex-col gap-4 p-4">
      <h1 className="titulo-painel">{t.microsoft365.titulo}</h1>
      <p className="text-sm">{textoEstadoM365(estado) || t.microsoft365.intro}</p>
      {erro && (
        <p role="alert" className="text-sm text-[var(--color-error)]">
          {erro}
        </p>
      )}
      <p className="text-sm">{t.microsoft365.ligar}</p>
      <InterruptorIntegracao nome="outlook_web" />
      <InterruptorIntegracao nome="teams_web" />
      <button
        type="button"
        disabled={estado?.estado === 'aguardando'}
        onClick={() => void entrar()}
        className="self-start rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
      >
        {t.microsoft365.entrar}
      </button>
    </div>
  );
}
