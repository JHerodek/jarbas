/** Estados visuais do avatar e como cada um altera o movimento e o brilho. */
export const ESTADOS_AVATAR = ['repouso', 'ouvindo', 'pensando', 'falando'] as const;
export type EstadoAvatar = (typeof ESTADOS_AVATAR)[number];

export interface ConfiguracaoEstado {
  /** Rotação em radianos por segundo, em torno do eixo vertical. */
  rotacao: number;
  /** Velocidade de rotação dos anéis de HUD. */
  anel: number;
  /** Intensidade do brilho das arestas (0 a 1). */
  brilho: number;
}

const CONFIGURACOES: Record<EstadoAvatar, ConfiguracaoEstado> = {
  repouso: { rotacao: 0.2, anel: 0.3, brilho: 0.6 },
  ouvindo: { rotacao: 0.05, anel: 0.8, brilho: 0.9 },
  pensando: { rotacao: 0.5, anel: 1.4, brilho: 0.75 },
  falando: { rotacao: 0.1, anel: 0.6, brilho: 1 },
};

export function configuracaoDoEstado(estado: EstadoAvatar): ConfiguracaoEstado {
  return CONFIGURACOES[estado];
}
