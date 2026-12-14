import { MemoryBrowser } from '../components/Desktop/MemoryBrowser';
import { useAppStore } from '../lib/store';
import { central } from '../i18n/pt-BR/central';

export function MemoriaPage() {
  const apiUrl = useAppStore((s) => s.settings.apiUrl);
  return (
    <div className="flex-1 min-h-0 overflow-auto p-4">
      <h1 className="titulo-painel mb-3">{central.paginas.memoria}</h1>
      <MemoryBrowser apiUrl={apiUrl} />
    </div>
  );
}
