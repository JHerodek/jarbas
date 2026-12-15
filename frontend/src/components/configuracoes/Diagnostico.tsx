import { useState } from 'react';
import { configuracoesAlfred as t } from '../../i18n/pt-BR/configuracoes-alfred';
import {
  baixarTexto,
  formatarDiagnostico,
  lerLog,
  rodarDiagnostico,
  type Verificacao,
} from '../../lib/diagnostico';

const ROTULO = {
  true: t.diagnostico.ok,
  false: t.diagnostico.falhou,
  null: t.diagnostico.opcional,
};

/** Testa, neste computador, cada peça de que o Alfred depende e mostra onde falha. */
export function Diagnostico() {
  const [resultado, setResultado] = useState<Verificacao[] | null>(null);
  const [rodando, setRodando] = useState(false);
  const [erro, setErro] = useState(false);
  const [copiado, setCopiado] = useState(false);
  const [avisoLog, setAvisoLog] = useState<string | null>(null);

  const testar = async () => {
    setRodando(true);
    setErro(false);
    setCopiado(false);
    try {
      setResultado(await rodarDiagnostico());
    } catch {
      setErro(true);
    } finally {
      setRodando(false);
    }
  };

  const copiar = async () => {
    if (!resultado) return;
    try {
      await navigator.clipboard.writeText(formatarDiagnostico(resultado));
      setCopiado(true);
    } catch {
      setCopiado(false);
    }
  };

  const usarLog = async (acao: 'baixar' | 'copiar') => {
    setAvisoLog(null);
    try {
      const texto = await lerLog();
      if (acao === 'baixar') {
        baixarTexto('alfred-log.txt', texto);
        setAvisoLog(t.diagnostico.logBaixado);
      } else {
        await navigator.clipboard.writeText(texto);
        setAvisoLog(t.diagnostico.logCopiado);
      }
    } catch {
      setAvisoLog(t.diagnostico.logFalhou);
    }
  };

  return (
    <section aria-labelledby="sec-diagnostico" className="flex flex-col gap-2">
      <h2 id="sec-diagnostico" className="font-medium">
        {t.secoes.diagnostico}
      </h2>
      <p className="text-xs text-[var(--color-text-tertiary)]">{t.diagnostico.ajuda}</p>
      <div className="flex gap-2">
        <button
          type="button"
          disabled={rodando}
          onClick={() => void testar()}
          className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
        >
          {rodando ? t.diagnostico.testando : t.diagnostico.testar}
        </button>
        {resultado && (
          <button
            type="button"
            onClick={() => void copiar()}
            className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
          >
            {copiado ? t.diagnostico.copiado : t.diagnostico.copiar}
          </button>
        )}
      </div>
      <p className="text-xs text-[var(--color-text-tertiary)]">{t.diagnostico.ajudaLog}</p>
      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => void usarLog('baixar')}
          className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
        >
          {t.diagnostico.baixarLog}
        </button>
        <button
          type="button"
          onClick={() => void usarLog('copiar')}
          className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
        >
          {t.diagnostico.copiarLog}
        </button>
      </div>
      {avisoLog && (
        <p role="status" className="text-sm">
          {avisoLog}
        </p>
      )}
      {erro && (
        <p role="alert" className="text-sm text-[var(--color-error)]">
          {t.diagnostico.falhaGeral}
        </p>
      )}
      {resultado && (
        <ul className="flex flex-col gap-1 text-sm">
          {resultado.map((v) => (
            <li key={v.id}>
              <strong>
                [{ROTULO[String(v.ok) as keyof typeof ROTULO]}] {v.titulo}
              </strong>
              <span className="block text-[var(--color-text-secondary)]">{v.detalhe}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
