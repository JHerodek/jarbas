import { apiFetch } from './api';

// Foto da telemetria: recursos do computador e a última resposta do chat (CA-16).
export interface SnapshotTelemetria {
  cpu_percentual: number;
  ram_percentual: number;
  ram_usada_mb: number;
  ram_total_mb: number;
  temperatura_c: number | null;
  motor: string | null;
  tokens_por_segundo: number | null;
  latencia_primeiro_token_ms: number | null;
  ferramentas_em_uso: string[];
}

export async function buscarTelemetria(): Promise<SnapshotTelemetria> {
  const res = await apiFetch('/alfred/telemetria');
  if (!res.ok) {
    throw new Error(`Telemetria indisponível (${res.status}).`);
  }
  return (await res.json()) as SnapshotTelemetria;
}
