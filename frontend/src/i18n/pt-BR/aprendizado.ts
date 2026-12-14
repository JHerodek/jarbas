// Textos da curva de aprendizado (components/Desktop/LearningCurve.tsx).
export const aprendizado = {
  carregando: 'Carregando dados de aprendizado…',
  titulo: 'Curva de aprendizado',
  politica: {
    titulo: 'Configuração da política',
    nome: 'Política',
    desconhecida: 'desconhecida',
    status: 'Status',
    ativada: 'Ativada',
    desativada: 'Desativada',
    intervaloAtualizacao: 'Intervalo de atualização',
  },
  contadores: {
    titulo: 'Contadores',
    rastros: 'Rastros totais',
    atualizacoes: 'Atualizações da política',
    exemplosIcl: 'Exemplos ICL',
    habilidades: 'Habilidades descobertas',
  },
  grafico: {
    titulo: 'Acurácia do roteamento ao longo do tempo',
    acuracia: 'Acurácia %',
    latencia: 'Latência (ms)',
  },
  pesosGrpo: {
    titulo: 'Pesos de roteamento GRPO',
    classeConsulta: 'Classe de consulta',
    modelo: 'Modelo',
    peso: 'Peso',
  },
  bracos: {
    titulo: 'Estatísticas dos braços do bandit',
    modelo: 'Modelo',
    acionamentos: 'Acionamentos',
    recompensaMedia: 'Recompensa média',
    ucb: 'UCB',
  },
} as const;
