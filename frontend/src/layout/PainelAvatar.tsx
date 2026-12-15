import type { ReactNode } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { central } from '../i18n/pt-BR/central';
import { NeuralAvatar } from '../avatar/NeuralAvatar';
import { useBocaStore } from '../avatar/bocaStore';
import type { EstadoAvatar } from '../avatar/estados';
import { useAppStore } from '../lib/store';
import { useTtsStore } from '../lib/tts';

interface Props {
  aberto: boolean;
  onAlternar: () => void;
  /** Conteúdo abaixo do avatar (a telemetria compacta). */
  children?: ReactNode;
}

/** Painel do avatar em malha wireframe (F1-T08). Recolhe em telas estreitas. */
export function PainelAvatar({ aberto, onAlternar, children }: Props) {
  const boca = useBocaStore((s) => s.boca);
  const ouvindo = useBocaStore((s) => s.ouvindo);
  const falando = useTtsStore((s) => s.state === 'speaking');
  const pensando = useAppStore((s) => s.streamState.isStreaming);
  // Prioridade: gravando, depois falando, depois aguardando a resposta do chat.
  const estado: EstadoAvatar = ouvindo
    ? 'ouvindo'
    : falando
      ? 'falando'
      : pensando
        ? 'pensando'
        : 'repouso';

  if (!aberto) {
    return (
      <div className="hidden lg:flex shrink-0 items-start p-2">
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
      className="hidden lg:flex w-72 xl:w-80 2xl:w-[26rem] shrink-0 flex-col gap-3 overflow-y-auto p-3"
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
      <div className="flex min-h-[16rem] flex-1 items-center justify-center">
        <NeuralAvatar ativo={aberto} estado={estado} mouthOpen={boca} />
      </div>
      {children}
    </section>
  );
}
