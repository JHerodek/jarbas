import { central } from '../i18n/pt-BR/central';
import { CARTOES_TELEMETRIA, type CartaoTelemetria } from './telemetria-simulada';

const TITULOS: Record<CartaoTelemetria['id'], { titulo: string; descricao: string }> = {
  carga: { titulo: central.telemetria.cargaTitulo, descricao: central.telemetria.cargaDescricao },
  vazao: { titulo: central.telemetria.vazaoTitulo, descricao: central.telemetria.vazaoDescricao },
  voz: { titulo: central.telemetria.vozTitulo, descricao: central.telemetria.vozDescricao },
  ferramentas: {
    titulo: central.telemetria.ferramentasTitulo,
    descricao: central.telemetria.ferramentasDescricao,
  },
};

/** Coluna à direita com um cartão por indicador. Recolhe em telas estreitas. */
export function ColunaTelemetria() {
  return (
    <aside
      aria-label={central.telemetria.titulo}
      className="hidden lg:flex w-64 shrink-0 flex-col gap-3 p-3 overflow-y-auto"
    >
      <h2 className="titulo-painel">{central.telemetria.titulo}</h2>
      {CARTOES_TELEMETRIA.map((cartao) => (
        <section
          key={cartao.id}
          data-cartao={cartao.id}
          className="rounded-md border border-[var(--color-border)] p-3"
        >
          <h3 className="text-xs uppercase tracking-wide text-[var(--color-text-tertiary)]">
            {TITULOS[cartao.id].titulo}
          </h3>
          <p className="mt-1 text-lg font-semibold text-[var(--color-accent)]">{cartao.valor}</p>
          <p className="text-xs text-[var(--color-text-tertiary)]">{cartao.detalhe}</p>
          <p className="mt-1 text-[10px] text-[var(--color-text-tertiary)]">{TITULOS[cartao.id].descricao}</p>
        </section>
      ))}
      <p className="text-[10px] text-[var(--color-text-tertiary)]">{central.telemetria.aviso}</p>
    </aside>
  );
}
