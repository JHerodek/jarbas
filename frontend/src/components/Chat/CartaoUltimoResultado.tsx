import { useEffect, useState } from 'react';
import {
  listarAutomacoes,
  ultimoResultado,
  type Automacao,
} from '../../lib/automacoes-api';
import { automacoes as tx } from '../../i18n/pt-BR/automacoes';

/** Mostra o resultado mais recente de uma automação. O texto vai como texto puro (sem HTML). */
export function CartaoResultado({ automacao }: { automacao: Automacao }) {
  return (
    <section className="mx-auto my-4 max-w-[var(--chat-max-width)] rounded-md border p-3">
      <h3 className="font-medium">{tx.cartaoTitulo}</h3>
      <p className="text-sm opacity-70">
        {tx.cartaoNome}
        {automacao.nome}
      </p>
      <pre className="mt-2 whitespace-pre-wrap text-sm">{automacao.ultimo_resultado}</pre>
    </section>
  );
}

export function CartaoUltimoResultado() {
  const [automacao, setAutomacao] = useState<Automacao | undefined>(undefined);

  useEffect(() => {
    let vivo = true;
    // Sem resultado para mostrar ou sem conexão: o cartão simplesmente não aparece.
    listarAutomacoes()
      .then((dados) => {
        if (vivo) setAutomacao(ultimoResultado(dados.automacoes));
      })
      .catch(() => undefined);
    return () => {
      vivo = false;
    };
  }, []);

  if (!automacao) return null;
  return <CartaoResultado automacao={automacao} />;
}
