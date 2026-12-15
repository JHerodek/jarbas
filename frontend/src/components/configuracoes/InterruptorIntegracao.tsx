import { useEffect, useState } from 'react';
import { configuracoesAlfred as t } from '../../i18n/pt-BR/configuracoes-alfred';
import {
  lerConfiguracoesAlfred,
  mensagemDeErro,
  salvarIntegracao,
} from '../../lib/configuracoes-alfred';

interface Props {
  /** Nome da integração no servidor (ex.: `whatsapp_baileys`). */
  nome: keyof typeof t.integracoes & string;
  /** Roda depois de a integração ser salva (ex.: reler o estado da aba). */
  aoMudar?: () => void;
}

/** Liga ou desliga uma integração na própria aba que depende dela. Nascem desligadas. */
export function InterruptorIntegracao({ nome, aoMudar }: Props) {
  const [ligada, setLigada] = useState<boolean | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    void lerConfiguracoesAlfred()
      .then((dados) => setLigada(dados.integracoes[nome] === true))
      .catch(() => setLigada(null));
  }, [nome]);

  const alterar = async (nova: boolean) => {
    setErro(null);
    try {
      const res = await salvarIntegracao(nome, nova);
      if (!res.ok) {
        setErro(await mensagemDeErro(res, t.falhaSalvar));
        return;
      }
      setLigada(nova);
      aoMudar?.();
    } catch {
      setErro(t.falhaSalvar);
    }
  };

  return (
    <div className="flex flex-col gap-1">
      <label className="flex items-center gap-3 text-sm">
        <input
          type="checkbox"
          role="switch"
          aria-checked={ligada === true}
          checked={ligada === true}
          disabled={ligada === null}
          onChange={(e) => void alterar(e.target.checked)}
        />
        <span>{t.integracoes[nome]}</span>
        <span className="text-[var(--color-text-tertiary)]">
          {ligada ? t.integracoes.ligada : t.integracoes.desligada}
        </span>
      </label>
      {erro && (
        <p role="alert" className="text-sm text-[var(--color-error)]">
          {erro}
        </p>
      )}
    </div>
  );
}
