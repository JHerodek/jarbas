// Textos do navegador de memória (components/Desktop/MemoryBrowser.tsx).
export const memoria = {
  titulo: 'Navegador de memória',
  estatisticas: {
    backend: 'Backend',
    documentos: 'Documentos',
    trechos: 'Trechos',
    tamanhoIndice: 'Tamanho do índice',
  },
  buscarPlaceholder: 'Buscar na memória…',
  buscando: 'Buscando…',
  buscar: 'Buscar',
  nenhumResultado: (consulta: string) => `Nenhum resultado para "${consulta}"`,
  mostrando: (exibidos: number, total: number) => `Mostrando ${exibidos} de ${total} resultados`,
  relevancia: 'Relevância',
  digiteConsulta: 'Digite uma consulta para buscar na memória',
} as const;
