import { create } from 'zustand';

/** Estado da voz que move o avatar: abertura da boca (0 a 1) e se o microfone está gravando. */
interface BocaStore {
  boca: number;
  ouvindo: boolean;
  definirBoca: (boca: number) => void;
  definirOuvindo: (ouvindo: boolean) => void;
}

export const useBocaStore = create<BocaStore>((set) => ({
  boca: 0,
  ouvindo: false,
  definirBoca: (boca) => set({ boca }),
  definirOuvindo: (ouvindo) => set({ ouvindo }),
}));
