import { apiFetch } from './api';
import { mensagemDeErro } from './configuracoes-alfred';
import { automacoes as tx } from '../i18n/pt-BR/automacoes';

export interface Automacao {
  id: string;
  nome: string;
  funcao: string;
  horario: string;
  dias: string;
  ativa: boolean;
  proxima_execucao: string | null;
  ultima_execucao: string | null;
  ultimo_erro: string | null;
  ultimo_resultado: string | null;
}

export interface ListaAutomacoes {
  automacoes: Automacao[];
  funcoes: string[];
}

export interface NovaAutomacao {
  nome: string;
  funcao: string;
  horario: string;
  dias: string;
}

export interface EdicaoAutomacao {
  nome?: string;
  horario?: string;
  dias?: string;
}

async function enviar(
  caminho: string,
  metodo: 'POST' | 'PATCH' | 'DELETE',
  corpo?: unknown,
): Promise<Response> {
  return apiFetch(caminho, {
    method: metodo,
    headers: { 'Content-Type': 'application/json' },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  });
}

async function lerResposta<T>(res: Response, generica: string): Promise<T> {
  if (!res.ok) throw new Error(await mensagemDeErro(res, generica));
  return (await res.json()) as T;
}

export async function listarAutomacoes(): Promise<ListaAutomacoes> {
  return lerResposta(await apiFetch('/alfred/automacoes'), tx.erroCarregar);
}

export async function criarAutomacao(nova: NovaAutomacao): Promise<Automacao> {
  return lerResposta(await enviar('/alfred/automacoes', 'POST', nova), tx.erroSalvar);
}

export async function editarAutomacao(id: string, edicao: EdicaoAutomacao): Promise<Automacao> {
  const caminho = `/alfred/automacoes/${encodeURIComponent(id)}`;
  return lerResposta(await enviar(caminho, 'PATCH', edicao), tx.erroSalvar);
}

export async function definirAutomacaoAtiva(id: string, ativa: boolean): Promise<Automacao> {
  const caminho = `/alfred/automacoes/${encodeURIComponent(id)}/ativa`;
  return lerResposta(await enviar(caminho, 'PATCH', { ativa }), tx.erroSalvar);
}

export async function apagarAutomacao(id: string): Promise<void> {
  const res = await enviar(`/alfred/automacoes/${encodeURIComponent(id)}`, 'DELETE');
  if (!res.ok) throw new Error(await mensagemDeErro(res, tx.erroApagar));
}

/** A automação cujo resultado de execução é o mais recente, ou undefined se nenhuma rodou. */
export function ultimoResultado(automacoes: Automacao[]): Automacao | undefined {
  const com = automacoes.filter((a) => a.ultimo_resultado !== null);
  if (com.length === 0) return undefined;
  const tempo = (a: Automacao) => Date.parse(a.ultima_execucao ?? '') || 0;
  return com.reduce((melhor, atual) => (tempo(atual) > tempo(melhor) ? atual : melhor));
}
