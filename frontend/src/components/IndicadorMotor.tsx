import { useEffect, useState } from 'react';
import { fetchEstadoMotor, type EstadoMotor } from '../lib/api';
import { central } from '../i18n/pt-BR/central';

const INTERVALO_MS = 15000;

export interface LeituraMotor {
  estado: EstadoMotor;
  latenciaMs: number;
}

/** Rótulo do chip: "Gemini (online)", "Local (offline)" ou "Sem motor disponível". */
export function rotuloMotor(estado: EstadoMotor | null): string {
  if (estado === null) return central.motor.verificando;
  if (estado.motor === 'foundry') return central.motor.local;
  // Logo depois de trocar o motor, ainda não houve resposta: vale o que foi escolhido.
  if (estado.motor === null && estado.preferido === 'foundry') return central.motor.local;
  if (estado.nuvem_online) {
    const nome = central.motor.nomes.gemini;
    return `${nome} (${central.motor.nuvem})`;
  }
  return central.motor.offline;
}

/** Chip do motor ativo no cabeçalho, com a latência da última leitura. */
export function IndicadorMotor() {
  const [leitura, setLeitura] = useState<LeituraMotor | null>(null);

  useEffect(() => {
    let cancelado = false;
    const ler = async () => {
      const inicio = performance.now();
      try {
        const estado = await fetchEstadoMotor();
        if (!cancelado) setLeitura({ estado, latenciaMs: Math.round(performance.now() - inicio) });
      } catch {
        if (!cancelado) setLeitura(null);
      }
    };
    void ler();
    const intervalo = setInterval(ler, INTERVALO_MS);
    return () => {
      cancelado = true;
      clearInterval(intervalo);
    };
  }, []);

  const estado = leitura?.estado ?? null;
  const cor =
    estado?.nuvem_online || estado?.motor === 'foundry'
      ? 'text-[var(--color-accent)]'
      : 'text-[var(--color-text-tertiary)]';

  return (
    <span
      data-motor
      title={central.motor.aviso}
      className={`inline-flex items-center gap-2 rounded-md border border-[var(--color-border)] px-2 py-0.5 text-xs ${cor}`}
    >
      <span>{rotuloMotor(estado)}</span>
      {leitura && (
        <span className="text-[var(--color-text-tertiary)]">{leitura.latenciaMs} ms</span>
      )}
    </span>
  );
}
