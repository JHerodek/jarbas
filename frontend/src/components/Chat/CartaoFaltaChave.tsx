import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import { faltaChave as tx } from '../../i18n/pt-BR/configuracoes-alfred';
import { lerConfiguracoesAlfred, precisaDeChaveGemini } from '../../lib/configuracoes-alfred';

/** Rota da tela de configurações, já no campo da chave. */
export const ROTA_CAMPO_CHAVE = '/configuracoes-alfred#chave';

interface Props {
  onColocarChave: () => void;
}

/** Cartão de apresentação: explica a falta da chave e leva ao campo. */
export function CartaoFaltaChave({ onColocarChave }: Props) {
  return (
    <section
      role="alert"
      aria-labelledby="falta-chave-titulo"
      className="mx-auto my-4 flex max-w-[var(--chat-max-width)] flex-col gap-2 rounded-md border border-[var(--color-border)] p-4"
    >
      <h3 id="falta-chave-titulo" className="font-medium">{tx.titulo}</h3>
      <p className="text-sm">{tx.explicacao}</p>
      <a
        href={tx.linkUrl}
        target="_blank"
        rel="noopener noreferrer"
        className="self-start text-sm underline"
        style={{ color: 'var(--color-accent)' }}
      >
        {tx.linkTexto}
      </a>
      <p className="text-xs text-[var(--color-text-tertiary)]">{tx.privacidade}</p>
      <button
        type="button"
        onClick={onColocarChave}
        className="self-start rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
      >
        {tx.botao}
      </button>
    </section>
  );
}

/** Mostra o cartão só quando o motor é o Gemini e não há chave. Sem rede, não aparece. */
export function CartaoFaltaChaveAuto() {
  const navigate = useNavigate();
  const [falta, setFalta] = useState(false);

  useEffect(() => {
    let vivo = true;
    lerConfiguracoesAlfred()
      .then((dados) => vivo && setFalta(precisaDeChaveGemini(dados)))
      .catch(() => undefined);
    return () => {
      vivo = false;
    };
  }, []);

  if (!falta) return null;
  return <CartaoFaltaChave onColocarChave={() => navigate(ROTA_CAMPO_CHAVE)} />;
}
