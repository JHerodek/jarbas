/** Chamadas do motor OpenAI por chave de API (FU-T17). A chave inteira nunca volta do servidor. */
import { apiFetch } from './api';

export interface EstadoOpenAI {
  conectada: boolean;
  mascarada: string | null;
  vem_do_ambiente: boolean;
  modelo: string | null;
}

export interface ModelosOpenAI {
  modelos: string[];
  escolhido: string | null;
}

export async function lerEstadoOpenAI(): Promise<EstadoOpenAI> {
  const res = await apiFetch('/alfred/openai/estado');
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export const salvarChaveOpenAI = (valor: string) =>
  apiFetch('/alfred/openai/chave', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ valor }),
  });

export const removerChaveOpenAI = () => apiFetch('/alfred/openai/chave', { method: 'DELETE' });

export async function lerModelosOpenAI(): Promise<ModelosOpenAI> {
  const res = await apiFetch('/alfred/openai/modelos');
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export const salvarModeloOpenAI = (modelo: string) =>
  apiFetch('/alfred/openai/modelo', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ modelo }),
  });

/** Texto de status: a chave aparece só mascarada (4 últimos caracteres). */
export function textoEstadoOpenAI(
  estado: EstadoOpenAI | null,
  t: {
    semChave: string;
    comChave: (m: string) => string;
    doAmbiente: (m: string) => string;
  },
): string {
  if (!estado) return '';
  if (!estado.conectada || !estado.mascarada) return t.semChave;
  return estado.vem_do_ambiente ? t.doAmbiente(estado.mascarada) : t.comChave(estado.mascarada);
}
