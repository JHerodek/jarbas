import { create } from 'zustand';

export type EstadoEscuta = 'desligada' | 'ouvindo' | 'chamado' | 'processando' | 'erro';

const CHAVE = 'alfred.escutaPorNome';

function lerLigada(): boolean {
  try {
    return globalThis.localStorage?.getItem(CHAVE) === '1';
  } catch {
    return false;
  }
}

/** Estado da escuta por nome. Nasce desligada; só o usuário liga (FU-T27). */
interface EscutaStore {
  ligada: boolean;
  estado: EstadoEscuta;
  erro: string | null;
  /** Comando ouvido, à espera de a tela de chat enviá-lo. */
  comandoPendente: string | null;
  definirLigada: (ligada: boolean) => void;
  definirEstado: (estado: EstadoEscuta, erro?: string | null) => void;
  entregarComando: (texto: string) => void;
  consumirComando: () => string | null;
}

export const useEscutaStore = create<EscutaStore>((set, get) => ({
  ligada: lerLigada(),
  estado: 'desligada',
  erro: null,
  comandoPendente: null,
  definirLigada: (ligada) => {
    try {
      globalThis.localStorage?.setItem(CHAVE, ligada ? '1' : '0');
    } catch {
      // sem armazenamento: vale só nesta sessão
    }
    set({ ligada, estado: ligada ? 'ouvindo' : 'desligada', erro: null });
  },
  definirEstado: (estado, erro = null) => set({ estado, erro }),
  entregarComando: (texto) => set({ comandoPendente: texto }),
  consumirComando: () => {
    const texto = get().comandoPendente;
    if (texto !== null) set({ comandoPendente: null });
    return texto;
  },
}));
