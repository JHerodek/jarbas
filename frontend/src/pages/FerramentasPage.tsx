import { central } from '../i18n/pt-BR/central';

export function FerramentasPage() {
  return (
    <div className="flex-1 min-h-0 overflow-auto p-4">
      <h1 className="titulo-painel mb-3">{central.paginas.ferramentas}</h1>
      <p className="text-sm text-[var(--color-text-muted)]">{central.paginas.ferramentasEmConstrucao}</p>
    </div>
  );
}
