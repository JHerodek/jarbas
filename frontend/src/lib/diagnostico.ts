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

export async function lerLog(): Promise<string> {
  const res = await apiFetch('/alfred/log');
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.text();
}

/** Salva um texto como arquivo pelo navegador (no app, abre a janela de salvar). */
export function baixarTexto(nome: string, texto: string): void {
  const url = URL.createObjectURL(new Blob([texto], { type: 'text/plain;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = nome;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

const MARCA = { true: 'OK', false: 'FALHOU', null: 'OPCIONAL' } as const;

/** Texto para copiar e colar (sem segredos: o servidor já devolve só o que é seguro mostrar). */
export function formatarDiagnostico(verificacoes: Verificacao[]): string {
  return verificacoes
    .map((v) => `[${MARCA[String(v.ok) as keyof typeof MARCA]}] ${v.titulo}: ${v.detalhe}`)
    .join('\n');
}

const MAX_RELATOS_POR_SESSAO = 20;
let relatosEnviados = 0;

/** A tela conta ao servidor um erro que só ela viu (o botão "não fez nada"). Entra no log para
 * baixar. Nunca lança e nunca manda mais que o necessário. */
export function relatarAoLog(origem: string, erro: unknown): void {
  if (relatosEnviados >= MAX_RELATOS_POR_SESSAO) return;
  relatosEnviados += 1;
  const nome = erro instanceof Error ? erro.name : '';
  const texto = erro instanceof Error ? erro.message : String(erro);
  const mensagem = (nome ? `${nome}: ${texto}` : texto).slice(0, 500);
  void apiFetch('/alfred/log/interface', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ origem: origem.slice(0, 40), mensagem }),
  }).catch(() => undefined);
}
