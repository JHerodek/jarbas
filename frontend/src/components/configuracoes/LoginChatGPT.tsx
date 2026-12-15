import { useEffect, useState } from 'react';
import { chatgpt as t } from '../../i18n/pt-BR/chatgpt';
import {
  entrarChatGPT,
  lerEstadoChatGPT,
  lerModelosChatGPT,
  sairChatGPT,
  salvarModeloChatGPT,
  textoEstadoChatGPT,
  type EstadoChatGPT,
} from '../../lib/chatgpt-api';
import { mensagemDeErro } from '../../lib/configuracoes-alfred';

const INTERVALO_MS = 2000;

interface PainelProps {
  estado: EstadoChatGPT | null;
  modelos: string[] | null;
  aviso: string | null;
  aoEntrar: () => void;
  aoSair: () => void;
  aoVerModelos: () => void;
  aoEscolherModelo: (modelo: string) => void;
}

/** Parte visual do painel (sem rede), para poder ser testada. */
export function PainelChatGPT({
  estado,
  modelos,
  aviso,
  aoEntrar,
  aoSair,
  aoVerModelos,
  aoEscolherModelo,
}: PainelProps) {
  const aguardando = estado?.estado === 'aguardando';
  const conectado = estado?.conectado === true;
  return (
    <section aria-labelledby="sec-chatgpt" className="flex flex-col gap-2">
      <h2 id="sec-chatgpt" className="font-medium">
        {t.secao}
      </h2>
      <p className="text-sm">{t.explicacao}</p>
      <p className="text-xs text-[var(--color-text-tertiary)]">{t.preview}</p>
      <p className="text-xs text-[var(--color-text-tertiary)]">{t.privacidade}</p>
      <p role="status" className="text-sm">
        {textoEstadoChatGPT(estado, t)}
      </p>
      {aviso && (
        <p role="alert" className="text-sm">
          {aviso}
        </p>
      )}
      <div className="flex gap-2">
        <button
          type="button"
          disabled={aguardando}
          onClick={aoEntrar}
          className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
        >
          {conectado ? t.entrarDeNovo : t.entrar}
        </button>
        {conectado && (
          <button
            type="button"
            onClick={aoSair}
            className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
          >
            {t.sair}
          </button>
        )}
      </div>
      {conectado && (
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

/** Seção "Conta do ChatGPT" das Configurações: entra, acompanha o login e escolhe o modelo. */
export function LoginChatGPT() {
  const [estado, setEstado] = useState<EstadoChatGPT | null>(null);
  const [modelos, setModelos] = useState<string[] | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  const atualizar = async () => {
    try {
      setEstado(await lerEstadoChatGPT());
    } catch {
      setAviso(t.erroGenerico);
    }
  };

  useEffect(() => {
    void atualizar();
  }, []);

  // Enquanto o usuário termina o login no navegador, pergunta o estado de tempos em tempos.
  useEffect(() => {
    if (estado?.estado !== 'aguardando') return;
    const id = window.setInterval(() => void atualizar(), INTERVALO_MS);
    return () => window.clearInterval(id);
  }, [estado?.estado]);

  return (
    <PainelChatGPT
      estado={estado}
      modelos={modelos}
      aviso={aviso}
      aoEntrar={async () => {
        setAviso(null);
        try {
          const res = await entrarChatGPT();
          if (res.ok) setEstado(await res.json());
          else setAviso(await mensagemDeErro(res, t.erroGenerico));
        } catch {
          setAviso(t.erroGenerico);
        }
      }}
      aoSair={async () => {
        setAviso(null);
        setModelos(null);
        try {
          const res = await sairChatGPT();
          if (!res.ok) setAviso(await mensagemDeErro(res, t.erroGenerico));
          await atualizar();
        } catch {
          setAviso(t.erroGenerico);
        }
      }}
      aoVerModelos={async () => {
        try {
          setModelos((await lerModelosChatGPT()).modelos);
        } catch {
          setAviso(t.falhaModelos);
        }
      }}
      aoEscolherModelo={async (modelo) => {
        if (!modelo) return;
        try {
          const res = await salvarModeloChatGPT(modelo);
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
