import {
  agruparFerramentas,
  type FerramentaAlfred,
} from "../../lib/ferramentas-api";
import { ferramentas as tx } from "../../i18n/pt-BR/ferramentas";

export const ROTA_CONFIGURACOES = "/configuracoes-alfred";

function nomeDaIntegracao(chave: string): string {
  return (tx.integracoes as Record<string, string>)[chave] ?? chave;
}

function CartaoFerramenta({ ferramenta }: { ferramenta: FerramentaAlfred }) {
  const desligada =
    ferramenta.integracao !== null && !ferramenta.integracao_ligada;
  return (
    <li
      className="rounded-md border border-[var(--color-border)] p-3"
      data-testid="ferramenta"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-medium">{ferramenta.descricao}</p>
        <code className="text-xs opacity-60">{ferramenta.nome}</code>
      </div>
      <p className="mt-1 flex flex-wrap gap-x-3 text-xs opacity-80">
        <span>
          {ferramenta.pede_confirmacao ? tx.pedeConfirmacao : tx.semConfirmacao}
        </span>
        {ferramenta.integracao === null ? (
          <span>{tx.semIntegracao}</span>
        ) : (
          <span>
            {nomeDaIntegracao(ferramenta.integracao)}:{" "}
            {desligada ? tx.integracaoDesligada : tx.integracaoLigada}
          </span>
        )}
      </p>
      {ferramenta.nota && <p className="mt-1 text-xs">{ferramenta.nota}</p>}
      {desligada && (
        <p className="mt-1 text-xs" role="status">
          <a className="underline" href={ROTA_CONFIGURACOES}>
            {tx.ligarEmConfiguracoes}
          </a>
        </p>
      )}
    </li>
  );
}

function Grupo({
  chave,
  itens,
}: {
  chave: "leitura" | "local" | "externa";
  itens: readonly FerramentaAlfred[];
}) {
  if (itens.length === 0) return null;
  const grupo = tx.grupos[chave];
  return (
    <section aria-labelledby={`grupo-${chave}`} className="mb-6">
      <h2 id={`grupo-${chave}`} className="text-lg font-semibold">
        {grupo.titulo}
      </h2>
      <p className="mb-3 text-sm opacity-70">{grupo.dica}</p>
      <ul className="space-y-2">
        {itens.map((f) => (
          <CartaoFerramenta key={f.nome} ferramenta={f} />
        ))}
      </ul>
    </section>
  );
}

export type EstadoFerramentas =
  | { fase: "carregando" }
  | { fase: "erro"; mensagem: string }
  | { fase: "pronto"; lista: readonly FerramentaAlfred[] };

export function ListaFerramentas({
  estado,
  aoTentarDeNovo,
}: {
  estado: EstadoFerramentas;
  aoTentarDeNovo: () => void;
}) {
  if (estado.fase === "carregando") return <p>{tx.carregando}</p>;
  if (estado.fase === "erro") {
    return (
      <div
        role="alert"
        className="rounded-md border border-[var(--color-error)] p-3 text-sm"
      >
        <p>{estado.mensagem}</p>
        <button
          type="button"
          className="mt-2 underline"
          onClick={aoTentarDeNovo}
        >
          {tx.tentarDeNovo}
        </button>
      </div>
    );
  }
  if (estado.lista.length === 0) return <p>{tx.vazio}</p>;
  const grupos = agruparFerramentas(estado.lista);
  return (
    <>
      <Grupo chave="leitura" itens={grupos.leitura} />
      <Grupo chave="local" itens={grupos.local} />
      <Grupo chave="externa" itens={grupos.externa} />
    </>
  );
}
