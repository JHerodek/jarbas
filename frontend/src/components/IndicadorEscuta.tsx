import { useEscutaStore, type EstadoEscuta } from '../lib/escutaStore';
import { voz } from '../i18n/pt-BR/voz';

/** Indicador fixo de que o microfone está aberto para ouvir "Alfred" (FU-T27). */
export function IndicadorEscuta() {
  const ligada = useEscutaStore((s) => s.ligada);
  const estado = useEscutaStore((s) => s.estado);
  const erro = useEscutaStore((s) => s.erro);
  return <IndicadorVisual ligada={ligada} estado={estado} erro={erro} />;
}

export function IndicadorVisual({
  ligada,
  estado,
  erro,
}: {
  ligada: boolean;
  estado: EstadoEscuta;
  erro: string | null;
}) {
  if (!ligada) return null;

  if (estado === 'erro') {
    return (
      <p role="alert" className="text-xs text-[var(--color-error)]">
        {erro ?? voz.escuta.indisponivel}
      </p>
    );
  }
  const texto =
    estado === 'chamado'
      ? voz.escuta.chamado
      : estado === 'processando'
        ? voz.escuta.processando
        : voz.escuta.ouvindo;
  return (
    <p role="status" className="flex items-center gap-2 text-xs">
      <span
        aria-hidden="true"
        className="inline-block h-2 w-2 rounded-full bg-[var(--color-error)]"
      />
      {texto}
    </p>
  );
}
