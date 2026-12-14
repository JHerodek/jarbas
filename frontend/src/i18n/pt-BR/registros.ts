// Textos da página de registros (logs).
export const registros = {
  titulo: 'Registros',
  entradas: (quantidade: number) => `${quantidade} ${quantidade === 1 ? 'entrada' : 'entradas'}`,
  copiarTudo: 'Copiar tudo',
  limpar: 'Limpar',
  descricao:
    'Atividade recente: eventos do chat, trocas de modelo, chamadas de ferramentas e mensagens do sistema nesta sessão.',
  semRegistros:
    'Nenhum registro ainda. Os registros aparecem conforme você conversa, troca de modelo e usa o Alfred.',
} as const;
