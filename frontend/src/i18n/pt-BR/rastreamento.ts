// Textos do depurador de rastros: usados por components/Desktop/TraceDebugger.tsx
// (chaves sem sufixo) e components/Dashboard/TraceDebugger.tsx (chaves "Painel").
export const rastreamento = {
  // Desktop
  titulo: 'Rastros',
  recentes: (n: number) => `${n} rastros recentes`,
  semRastros: 'Nenhum rastro disponível.',
  semRastrosDescricao: 'Os rastros são registrados quando as consultas são processadas pelo sistema.',
  selecioneRastro: 'Selecione um rastro da lista para ver seus passos.',
  carregandoRastro: 'Carregando rastro…',
  rastro: (id: string) => `Rastro ${id}`,
  consulta: (texto: string) => `Consulta: "${texto}"`,
  passos: (n: number) => `${n} passos`,
  passosRotulo: 'Passos:',
  total: 'Total:',
  criadoEm: 'Criado em:',
  semPassos: 'Este rastro não tem passos.',
  mostrarMenos: 'Mostrar menos',
  mostrarMais: (n: number) => `Mostrar mais ${n} campos…`,
  // Painel (Dashboard)
  tituloPainel: 'Depurador de rastros',
  erroCarregar: 'Não foi possível carregar os rastros',
  semRastrosPainel: 'Nenhum rastro ainda. Faça consultas para vê-las aqui.',
  selecioneRastroPainel: 'Selecione um rastro para ver os detalhes',
  consultaSemTitulo: 'Consulta sem título',
} as const;
