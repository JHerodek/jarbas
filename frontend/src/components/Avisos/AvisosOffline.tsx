import { useEffect } from 'react';
import { toast } from 'sonner';
import { buscarAvisos } from '../../lib/avisos-api';

// Intervalo igual ao da fila no backend: a cada 60 s a interface pergunta se há aviso novo.
export const INTERVALO_AVISOS_MS = 60_000;

// Entrega os avisos na ordem em que chegaram. Falha de rede aqui é silenciosa: a próxima
// rodada tenta de novo e a fila no backend não perde nada.
export async function entregarAvisos(
  buscar: () => Promise<string[]>,
  mostrar: (texto: string) => void,
): Promise<number> {
  let entregues = 0;
  try {
    for (const texto of await buscar()) {
      mostrar(texto);
      entregues += 1;
    }
  } catch {
    return 0;
  }
  return entregues;
}

export function AvisosOffline() {
  useEffect(() => {
    let ativo = true;
    const rodar = () => {
      if (ativo) void entregarAvisos(buscarAvisos, (texto) => toast.info(texto));
    };
    rodar();
    const id = window.setInterval(rodar, INTERVALO_AVISOS_MS);
    return () => {
      ativo = false;
      window.clearInterval(id);
    };
  }, []);
  return null;
}
