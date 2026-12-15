import { InterruptorEscuta } from './InterruptorEscuta';
import { useEffect, useRef, useState } from 'react';
import type { EstadoM365 } from '../../lib/configuracoes-alfred';
import { useAppStore } from '../../lib/store';
import { ChaveOpenAI } from './ChaveOpenAI';
import { Diagnostico } from './Diagnostico';
import { LoginChatGPT } from './LoginChatGPT';
import { ProgramasExtras } from './ProgramasExtras';
import { chatgpt as chatgptTextos } from '../../i18n/pt-BR/chatgpt';
import { openai as openaiTextos } from '../../i18n/pt-BR/openai';
import { configuracoesAlfred as t } from '../../i18n/pt-BR/configuracoes-alfred';
import {
  lerConfiguracoesAlfred,
  mensagemDeErro,
  salvarChaveGemini,
  salvarIntegracao,
  salvarMotor,
  salvarPastaOneDrive,
  type ConfiguracoesAlfred,
} from '../../lib/configuracoes-alfred';

const INTEGRACOES_EXIBIDAS = ['outlook_web', 'teams_web', 'whatsapp_baileys', 'onedrive_folder'];

/** Texto de status do login no Microsoft 365, sem jargão. */
export function textoEstadoM365(estado: EstadoM365 | null): string {
  if (!estado || estado.estado === 'nao_iniciado') return '';
  if (estado.estado === 'aguardando') return t.microsoft365.aguardando;
  if (estado.estado === 'conectado') return t.microsoft365.conectado;
  return estado.mensagem || t.microsoft365.erro;
}

/** Valor do campo da pasta depois de recarregar: só troca pelo salvo na primeira carga ou ao salvar a pasta. */
export function pastaAposCarregar(salva: string, digitada: string, sincronizar: boolean): string {
  return sincronizar ? salva : digitada;
}

/** Tela de configurações: motor, chave mascarada, pasta, integrações e login no Microsoft 365. */
export function ConfiguracoesAlfredPage() {
  const [dados, setDados] = useState<ConfiguracoesAlfred | null>(null);
  const [erroCarregar, setErroCarregar] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [chave, setChave] = useState('');
  const [pasta, setPasta] = useState('');
  const campoChave = useRef<HTMLInputElement>(null);
  const voz = useAppStore((st) => st.settings);
  const atualizarVoz = useAppStore((st) => st.updateSettings);

  // Vindo do cartão "Falta a chave do Gemini": leva o foco ao campo da chave.
  useEffect(() => {
    if (typeof window === 'undefined' || window.location.hash !== '#chave' || !dados) return;
    campoChave.current?.scrollIntoView?.({ block: 'center' });
    campoChave.current?.focus();
  }, [dados]);

  const carregar = async (sincronizarPasta = false) => {
    try {
      const atual = await lerConfiguracoesAlfred();
      setDados(atual);
      setPasta((digitada) =>
        pastaAposCarregar(atual.pasta_onedrive ?? '', digitada, sincronizarPasta),
      );
      setErroCarregar(false);
    } catch {
      setErroCarregar(true);
    }
  };

  useEffect(() => {
    void carregar(true);
  }, []);

  const aoSalvar = async (
    operacao: Promise<Response>,
    generica: string,
    sucesso: string,
    sincronizarPasta = false,
    usarMensagemDoServidor = false,
  ) => {
    setAviso(null);
    try {
      const res = await operacao;
      if (!res.ok) {
        setAviso(await mensagemDeErro(res, generica));
        return false;
      }
      const corpo = usarMensagemDoServidor
        ? ((await res.json().catch(() => null)) as { mensagem?: unknown } | null)
        : null;
      setAviso(typeof corpo?.mensagem === 'string' ? corpo.mensagem : sucesso);
      await carregar(sincronizarPasta);
      return true;
    } catch {
      setAviso(t.falhaSalvar);
      return false;
    }
  };

  if (erroCarregar) return <p role="alert">{t.erroCarregar}</p>;
  if (!dados) return <p>{t.carregando}</p>;

  const ambiente = dados.chave_gemini.vem_do_ambiente;

  return (
    <main className="mx-auto flex max-w-2xl flex-col gap-8 p-6">
      <h1 className="text-xl font-semibold">{t.titulo}</h1>
      {aviso && (
        <p role="status" className="text-sm">
          {aviso}
        </p>
      )}

      <Diagnostico />

      <InterruptorEscuta />

      <section aria-labelledby="sec-motor" className="flex flex-col gap-2">
        <h2 id="sec-motor" className="font-medium">
          {t.secoes.motor}
        </h2>
        <label className="flex flex-col gap-1 text-sm">
          {t.secoes.motor}
          <select
            value={dados.motor_ativo}
            onChange={(e) =>
              void aoSalvar(
                salvarMotor(e.target.value),
                t.falhaSalvar,
                t.motor.reinicio,
                false,
                true,
              )
            }
            className="rounded-md border border-[var(--color-border)] bg-transparent p-2"
          >
            <option value="gemini">{t.motor.gemini}</option>
            <option value="foundry">{t.motor.foundry}</option>
            <option value="chatgpt">{chatgptTextos.opcaoMotor}</option>
            <option value="openai">{openaiTextos.opcaoMotor}</option>
          </select>
        </label>
        <p className="text-xs text-[var(--color-text-tertiary)]">{t.motor.principal}</p>
        <p className="text-xs text-[var(--color-text-tertiary)]">{t.motor.aviso}</p>
      </section>

      <section aria-labelledby="sec-chave" className="flex flex-col gap-2">
        <h2 id="sec-chave" className="font-medium">
          {t.secoes.chave}
        </h2>
        <p className="text-sm">
          {dados.chave_gemini.mascarada
            ? `${t.chave.guardada} ${dados.chave_gemini.mascarada}`
            : t.chave.semChave}
        </p>
        {ambiente && (
          <p className="text-xs text-[var(--color-text-tertiary)]">{t.chave.doAmbiente}</p>
        )}
        <label className="flex flex-col gap-1 text-sm">
          {t.chave.campo}
          <input
            ref={campoChave}
            type="password"
            autoComplete="off"
            value={chave}
            onChange={(e) => setChave(e.target.value)}
            className="rounded-md border border-[var(--color-border)] bg-transparent p-2"
          />
        </label>
        <p className="text-xs text-[var(--color-text-tertiary)]">{t.chave.ajuda}</p>
        <button
          type="button"
          disabled={!chave.trim()}
          onClick={async () => {
            const ok = await aoSalvar(
              salvarChaveGemini(chave),
              t.falhaSalvar,
              t.chave.reiniciar,
              false,
              true,
            );
            if (ok) setChave('');
          }}
          className="self-start rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
        >
          {t.chave.salvar}
        </button>
      </section>

      <section aria-labelledby="sec-onedrive" className="flex flex-col gap-2">
        <h2 id="sec-onedrive" className="font-medium">
          {t.secoes.onedrive}
        </h2>
        {!dados.pasta_onedrive && <p className="text-sm">{t.onedrive.semPasta}</p>}
        <label className="flex flex-col gap-1 text-sm">
          {t.onedrive.campo}
          <input
            value={pasta}
            onChange={(e) => setPasta(e.target.value)}
            className="rounded-md border border-[var(--color-border)] bg-transparent p-2"
          />
        </label>
        <p className="text-xs text-[var(--color-text-tertiary)]">{t.onedrive.ajuda}</p>
        <button
          type="button"
          onClick={() => void aoSalvar(salvarPastaOneDrive(pasta), t.falhaSalvar, t.salvo, true)}
          className="self-start rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
        >
          {t.onedrive.salvar}
        </button>
      </section>

      <LoginChatGPT />
      <ChaveOpenAI />

      <section aria-labelledby="sec-voz" className="flex flex-col gap-2">
        <h2 id="sec-voz" className="font-medium">
          {t.secoes.voz}
        </h2>
        <label className="flex items-center justify-between gap-4 text-sm">
          <span>{t.voz.ditar}</span>
          <input
            type="checkbox"
            role="switch"
            aria-checked={voz.speechEnabled}
            checked={voz.speechEnabled}
            onChange={(e) => atualizarVoz({ speechEnabled: e.target.checked })}
          />
        </label>
        <label className="flex items-center justify-between gap-4 text-sm">
          <span>{t.voz.falar}</span>
          <input
            type="checkbox"
            role="switch"
            aria-checked={voz.voiceOutputEnabled}
            checked={voz.voiceOutputEnabled}
            onChange={(e) => atualizarVoz({ voiceOutputEnabled: e.target.checked })}
          />
        </label>
        <p className="text-xs text-[var(--color-text-tertiary)]">{t.voz.ajuda}</p>
      </section>

      <ProgramasExtras />

      <section aria-labelledby="sec-integracoes" className="flex flex-col gap-2">
        <h2 id="sec-integracoes" className="font-medium">
          {t.secoes.integracoes}
        </h2>
        {INTEGRACOES_EXIBIDAS.map((nome) => {
          const ligada = dados.integracoes[nome] === true;
          return (
            <label key={nome} className="flex items-center justify-between gap-4 text-sm">
              <span>{t.integracoes[nome as keyof typeof t.integracoes]}</span>
              <input
                type="checkbox"
                role="switch"
                aria-checked={ligada}
                checked={ligada}
                onChange={(e) =>
                  void aoSalvar(salvarIntegracao(nome, e.target.checked), t.falhaSalvar, t.salvo)
                }
              />
              <span className="sr-only">
                {ligada ? t.integracoes.ligada : t.integracoes.desligada}
              </span>
            </label>
          );
        })}
      </section>

      <section aria-labelledby="sec-m365" className="flex flex-col gap-2">
        <h2 id="sec-m365" className="font-medium">
          {t.secoes.microsoft365}
        </h2>
        <p className="text-sm">{t.microsoft365.texto}</p>
      </section>

      <section aria-labelledby="sec-whatsapp" className="flex flex-col gap-2">
        <h2 id="sec-whatsapp" className="font-medium">
          {t.secoes.whatsapp}
        </h2>
        <p className="text-sm">{t.whatsapp.texto}</p>
      </section>
    </main>
  );
}
