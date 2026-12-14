/** Chamadas e regras da tela de configurações do Alfred (F6-T04). */
import { apiFetch } from './api';

export interface ChaveGeminiInfo {
  mascarada: string | null;
  vem_do_ambiente: boolean;
  guardada: boolean;
}

export interface ConfiguracoesAlfred {
  motor_ativo: string;
  chave_gemini: ChaveGeminiInfo;
  pasta_onedrive: string | null;
  integracoes: Record<string, boolean>;
}

/** O motor principal é o Gemini e não há chave (nem guardada, nem no ambiente). */
export function precisaDeChaveGemini(dados: ConfiguracoesAlfred): boolean {
  const chave = dados.chave_gemini;
  return dados.motor_ativo === 'gemini' && !chave.guardada && !chave.vem_do_ambiente && !chave.mascarada;
}

export interface EstadoM365 {
  estado: 'nao_iniciado' | 'aguardando' | 'conectado' | 'erro';
  mensagem: string;
}

/** Tira a mensagem `detail` de um erro 422 do FastAPI, ou devolve o texto genérico. */
export async function mensagemDeErro(res: Response, generica: string): Promise<string> {
  try {
    const corpo = (await res.json()) as { detail?: unknown };
    if (typeof corpo.detail === 'string') return corpo.detail;
  } catch {
    // corpo que não é JSON: usa a mensagem genérica
  }
  return generica;
}

export async function lerConfiguracoesAlfred(): Promise<ConfiguracoesAlfred> {
  const res = await apiFetch('/alfred/configuracoes');
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function enviar(caminho: string, metodo: 'PUT' | 'POST', corpo?: unknown): Promise<Response> {
  return apiFetch(caminho, {
    method: metodo,
    headers: { 'Content-Type': 'application/json' },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  });
}

export const salvarChaveGemini = (valor: string) =>
  enviar('/alfred/configuracoes/chave-gemini', 'PUT', { valor });

export const salvarMotor = (motor: string) => enviar('/alfred/configuracoes/motor', 'PUT', { motor });

export const salvarPastaOneDrive = (caminho: string) =>
  enviar('/alfred/configuracoes/pasta-onedrive', 'PUT', { caminho });

export const salvarIntegracao = (nome: string, ligada: boolean) =>
  enviar(`/alfred/configuracoes/integracoes/${encodeURIComponent(nome)}`, 'PUT', { ligada });

export async function lerEstadoM365(): Promise<EstadoM365> {
  const res = await apiFetch('/alfred/configuracoes/microsoft-365');
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export const entrarMicrosoft365 = () => enviar('/alfred/configuracoes/microsoft-365/entrar', 'POST');
