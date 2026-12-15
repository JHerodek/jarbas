// Textos do sino de aprovações de ações do agente.
export const aprovacoes = {
  titulo: 'Aprovações do agente',
  pendentes: (n: number) => `${n} pendentes`,
  nenhuma: 'Nenhuma aprovação pendente',
  verDetalhes: 'Ver detalhes',
  ocultarDetalhes: 'Ocultar detalhes',
  aprovar: 'Aprovar',
  recusar: 'Recusar',
  falhaAcao: 'Não consegui concluir. A lista foi atualizada; tente de novo.',
  agoraMesmo: 'agora mesmo',
  minutosAtras: (n: number) => `há ${n} min`,
  horasAtras: (n: number) => `há ${n} h`,
  diasAtras: (n: number) => `há ${n} dias`,
  niveis: {
    trivial: 'Trivial',
    low: 'Baixo',
    medium: 'Médio',
    high: 'Alto',
  },
} as const;
