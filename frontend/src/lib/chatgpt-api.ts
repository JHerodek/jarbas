/** Chamadas do login com o ChatGPT (FU-T17). Nenhum token passa por aqui: só estado e e-mail. */
import { apiFetch } from './api';

export interface EstadoChatGPT {
  estado: 'nao_iniciado' | 'aguardando' | 'conectado' | 'erro';
  mensagem: string;
  conectado: boolean;
  email: string | null;
  modelo: string | null;
}

export interface ModelosChatGPT {
  modelos: string[];
  escolhido: string | null;
}

export async function lerEstadoChatGPT(): Promise<EstadoChatGPT> {
  const res = await apiFetch('/alfred/chatgpt/estado');
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export const entrarChatGPT = () => apiFetch('/alfred/chatgpt/entrar', { method: 'POST' });

export const sairChatGPT = () => apiFetch('/alfred/chatgpt/sair', { method: 'POST' });

export async function lerModelosChatGPT(): Promise<ModelosChatGPT> {
  const res = await apiFetch('/alfred/chatgpt/modelos');
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export const salvarModeloChatGPT = (modelo: string) =>
  apiFetch('/alfred/chatgpt/modelo', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ modelo }),
  });

/** Texto de status sem jargão: o e-mail da conta, o aguardo do navegador ou o erro. */
export function textoEstadoChatGPT(
  estado: EstadoChatGPT | null,
  t: {
    semLogin: string;
    aguardando: string;
    conectado: string;
    conectadoComo: (email: string) => string;
  },
): string {
  if (!estado) return '';
  if (estado.estado === 'aguardando') return t.aguardando;
  if (estado.estado === 'erro' && estado.mensagem) return estado.mensagem;
  if (estado.conectado) return estado.email ? t.conectadoComo(estado.email) : t.conectado;
  return t.semLogin;
}
