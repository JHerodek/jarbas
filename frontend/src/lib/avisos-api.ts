import { apiFetch } from './api';

// Avisos da fila offline: cada um aparece uma vez (o backend esvazia a lista na leitura).
export async function buscarAvisos(): Promise<string[]> {
  const res = await apiFetch('/alfred/avisos');
  if (!res.ok) {
    throw new Error(`Avisos indisponíveis (${res.status}).`);
  }
  const corpo = (await res.json()) as { avisos?: unknown };
  return Array.isArray(corpo.avisos) ? corpo.avisos.filter((a): a is string => typeof a === 'string') : [];
}
