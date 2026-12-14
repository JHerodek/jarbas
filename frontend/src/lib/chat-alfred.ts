/** Cliente do chat do Alfred com ferramentas e do portão de confirmação (F7-T02). */
import { apiFetch } from './api';
import { alfredChat } from '../i18n/pt-BR/alfred-chat';

export interface AcaoAlfred {
  id: string;
  ferramenta: string;
  texto: string;
  estado: string;
}

export interface TurnoAlfred {
  papel: 'user' | 'assistant';
  texto: string;
}

export interface RespostaAlfred {
  texto: string;
  motor: string;
  acoes_pendentes: AcaoAlfred[];
}

export interface DecisaoAlfred {
  estado: string;
  mensagem: string;
}

/** Lê a resposta; em erro, usa a mensagem em pt-BR que o servidor devolve em `detail`. */
async function lerResposta<T>(res: Response, falha: string): Promise<T> {
  if (!res.ok) {
    const dados = (await res.json().catch(() => ({}))) as { detail?: unknown };
    throw new Error(typeof dados.detail === 'string' ? dados.detail : falha);
  }
  return (await res.json()) as T;
}

export async function enviarAoAlfred(turnos: TurnoAlfred[]): Promise<RespostaAlfred> {
  const res = await apiFetch('/alfred/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mensagens: turnos }),
  });
  return lerResposta<RespostaAlfred>(res, alfredChat.falhaEnvio);
}

export async function listarAcoesAlfred(): Promise<AcaoAlfred[]> {
  const res = await apiFetch('/alfred/acoes');
  const dados = await lerResposta<{ acoes: AcaoAlfred[] }>(res, alfredChat.falhaEnvio);
  return dados.acoes;
}

export async function decidirAcaoAlfred(
  id: string,
  decisao: 'confirmar' | 'recusar',
): Promise<DecisaoAlfred> {
  const res = await apiFetch(`/alfred/acoes/${encodeURIComponent(id)}/${decisao}`, {
    method: 'POST',
  });
  return lerResposta<DecisaoAlfred>(res, alfredChat.falhaDecisao);
}

export async function abrirClaudeAlfred(): Promise<{ mensagem: string }> {
  const res = await apiFetch('/alfred/atalhos/abrir-claude', { method: 'POST' });
  return lerResposta<{ mensagem: string }>(res, alfredChat.abrirClaudeFalha);
}
