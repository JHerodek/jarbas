import { useEscutaStore } from '../../lib/escutaStore';
import { voz } from '../../i18n/pt-BR/voz';

/** Liga ou desliga a escuta por nome. Nasce desligada e pede confirmação ao ligar. */
export function InterruptorEscuta() {
  const ligada = useEscutaStore((s) => s.ligada);
  const definirLigada = useEscutaStore((s) => s.definirLigada);

  const alterar = (nova: boolean) => {
    if (nova && !window.confirm(voz.escuta.confirmar)) return;
    definirLigada(nova);
  };

  return (
    <section aria-labelledby="sec-escuta" className="flex flex-col gap-2">
      <h2 id="sec-escuta" className="font-medium">
        {voz.escuta.titulo}
      </h2>
      <label className="flex items-center gap-3 text-sm">
        <input
          type="checkbox"
          role="switch"
          aria-checked={ligada}
          checked={ligada}
          onChange={(e) => alterar(e.target.checked)}
        />
        <span>{voz.escuta.titulo}</span>
      </label>
      <p className="text-sm text-[var(--color-text-tertiary)]">{voz.escuta.ajuda}</p>
    </section>
  );
}
