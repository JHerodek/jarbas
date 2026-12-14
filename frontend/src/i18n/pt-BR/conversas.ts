// Textos da lista de conversas da barra lateral.
export const conversas = {
  agoraMesmo: 'Agora mesmo',
  minutosAtras: (n: number) => `há ${n} min`,
  horasAtras: (n: number) => `há ${n} h`,
  diasAtras: (n: number) => `há ${n} dias`,
  semResultados: 'Nenhuma conversa encontrada',
  semConversas: 'Nenhuma conversa ainda',
  pareAntesDeExcluir: 'Pare a geração antes de excluir esta conversa',
  excluirConversa: 'Excluir conversa',
} as const;
