import { apiFetch } from './api';
import { mensagemDeErro } from './configuracoes-alfred';

export interface ProgramaExtra {
  nome: string;
  caminho: string;
}

export const MAXIMO_PROGRAMAS = 50;

export async function lerProgramasExtras(): Promise<ProgramaExtra[]> {
  const res = await apiFetch('/alfred/programas');
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const dados = (await res.json()) as { programas: ProgramaExtra[] };
  return dados.programas;
}

/** Devolve `null` se salvou, ou a mensagem de erro do servidor. */
export async function salvarProgramasExtras(
  programas: readonly ProgramaExtra[],
  generica: string,
): Promise<string | null> {
  const res = await apiFetch('/alfred/programas', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ programas }),
  });
  return res.ok ? null : mensagemDeErro(res, generica);
}

/** Tira as linhas em que nada foi digitado e apara os espaços das outras. */
export function limparLinhas(linhas: readonly ProgramaExtra[]): ProgramaExtra[] {
  return linhas
    .map((l) => ({ nome: l.nome.trim(), caminho: l.caminho.trim() }))
    .filter((l) => l.nome !== '' || l.caminho !== '');
}

export function trocarLinha(
  linhas: readonly ProgramaExtra[],
  indice: number,
  campo: keyof ProgramaExtra,
  valor: string,
): ProgramaExtra[] {
  return linhas.map((l, i) => (i === indice ? { ...l, [campo]: valor } : l));
}

export function tirarLinha(linhas: readonly ProgramaExtra[], indice: number): ProgramaExtra[] {
  return linhas.filter((_, i) => i !== indice);
}
