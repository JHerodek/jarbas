import { ChevronLeft, ChevronRight } from 'lucide-react';
import { central } from '../i18n/pt-BR/central';

interface Props {
  aberto: boolean;
  onAlternar: () => void;
}

/** Espaço reservado do avatar (F1-T08). Recolhe em telas estreitas. */
export function PainelAvatar({ aberto, onAlternar }: Props) {
  if (!aberto) {
    return (
      <div className="hidden xl:flex shrink-0 items-start p-2">
        <button
          type="button"
          onClick={onAlternar}
          aria-label={central.avatar.expandir}
          title={central.avatar.expandir}
          className="rounded-md border border-[var(--color-border)] p-1.5 text-[var(--color-text-tertiary)] hover:text-[var(--color-accent)]"
        >
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    );
  }
  return (
    <section
      aria-label={central.avatar.titulo}
      className="hidden xl:flex w-80 shrink-0 flex-col gap-3 p-3"
    >
      <div className="flex items-center justify-between">
        <h2 className="titulo-painel">{central.avatar.titulo}</h2>
        <button
          type="button"
          onClick={onAlternar}
          aria-label={central.avatar.recolher}
          title={central.avatar.recolher}
          className="rounded-md p-1 text-[var(--color-text-tertiary)] hover:text-[var(--color-accent)]"
        >
          <ChevronRight className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      <div className="flex flex-1 items-center justify-center rounded-md border border-dashed border-[var(--color-border)] p-4 text-center text-xs text-[var(--color-text-tertiary)]">
        {central.avatar.reservado}
      </div>
    </section>
  );
}
