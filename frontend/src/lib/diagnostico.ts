import { apiFetch } from './api';

export interface Verificacao {
  id: string;
  titulo: string;
  /** true funciona, false falhou, null opcional e ausente. */
  ok: boolean | null;
  detalhe: string;
}

export async function rodarDiagnostico(): Promise<Verificacao[]> {
  const res = await apiFetch('/alfred/diagnostico');
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const dados = (await res.json()) as { verificacoes: Verificacao[] };
  return dados.verificacoes;
}

const MARCA = { true: 'OK', false: 'FALHOU', null: 'OPCIONAL' } as const;

/** Texto para copiar e colar (sem segredos: o servidor já devolve só o que é seguro mostrar). */
export function formatarDiagnostico(verificacoes: Verificacao[]): string {
  return verificacoes
    .map((v) => `[${MARCA[String(v.ok) as keyof typeof MARCA]}] ${v.titulo}: ${v.detalhe}`)
    .join('\n');
}
