// Textos da configuração inicial (tela de preparo, escolha e conexão de fontes, painel de sincronização).
export const configuracaoInicial = {
  // Tela de preparo do motor e do modelo
  titulo: 'Alfred',
  verificandoConfiguracao: 'Verificando a configuração salva...',
  conectandoServidorIA: 'Conectando ao seu servidor de IA...',
  preparandoIA: 'Preparando sua IA local...',
  etapaMotor: 'Motor de inferência',
  etapaModelo: 'Modelo de IA',
  etapaServidor: 'Servidor de API',
  etapaEndpoint: 'Endpoint',
  detalheIniciandoOllama: 'Iniciando o motor de inferência...',
  detalheCarregandoModelo: 'Carregando o modelo...',
  detalheIniciandoServidor: 'Iniciando o servidor...',
  detalheConectandoServidor: 'Conectando ao seu servidor...',
  detalheVerificandoEndpoint: 'Verificando o endpoint...',
  pronto: 'Pronto',
  aguardando: 'Aguardando...',

  // Tela "tudo pronto" (ReadyScreen)
  tudoPronto: 'Tudo pronto!',
  fontesConectadas: (quantidade: number, nomes: string) =>
    quantidade === 1
      ? `1 fonte conectada: ${nomes}.`
      : `${quantidade} fontes conectadas: ${nomes}.`,
  assistenteProntoSemFontes: 'Seu assistente pessoal está pronto para ajudar.',
  perguntarQualquerCoisa: 'Pergunte o que quiser sobre o seu trabalho e a sua vida.',
  experimentePerguntar: 'Experimente perguntar',
  abrirChat: 'Abrir o chat',
  perguntas: {
    emailsHoje: 'Quais e-mails precisam da minha atenção hoje?',
    agendaSemana: 'O que tenho na agenda esta semana?',
    slackOntem: 'Resuma as mensagens importantes do Slack de ontem',
    notasPlanejamento: 'Encontre minhas notas sobre planejamento de projetos',
    mensagensRecentes: 'Sobre o que eu tenho conversado por mensagem ultimamente?',
    colaboradores: 'Quem são meus colaboradores mais frequentes?',
    notasReunioes: 'Resuma minhas notas de reuniões recentes',
    focoHoje: 'O que devo priorizar hoje?',
    atividadeRecente: 'Resuma minha atividade recente',
    rascunhoAtualizacao: 'Me ajude a rascunhar uma atualização rápida',
  },

  // Escolha de fontes (SourcePicker)
  conecteSuasFontes: 'Conecte suas fontes',
  escolhaFontes: 'Escolha quais fontes de dados entram na sua base de conhecimento pessoal.',
  categoriaComunicacao: 'Comunicação',
  categoriaDocumentos: 'Documentos',
  categoriaInformacoesPessoais: 'Informações pessoais',
  selecioneFontes: 'Selecione fontes para continuar',
  conectarFontes: (quantidade: number) =>
    quantidade === 1 ? 'Conectar 1 fonte' : `Conectar ${quantidade} fontes`,

  // Conexão de fontes (SourceConnectFlow)
  fontes: 'Fontes',
  conectado: 'Conectado',
  todasConfiguradas: 'Todas as fontes configuradas',
  continuar: 'Continuar →',
  pular: 'Pular',
  pularPorEnquanto: 'Pular por enquanto',
  conectando: 'Conectando...',
  conectarNome: (nome: string) => `Conectar ${nome}`,
  verificarAcesso: 'Verificar acesso',
  informeCaminho: (nome: string) => `Informe o caminho da pasta local de ${nome}.`,
  conectarContaUmClique: (nome: string) => `Conecte sua conta de ${nome} com um clique.`,
  aguardandoAutorizacao: (nome: string) =>
    `Aguardando autorização de ${nome}... Conclua na janela do navegador.`,
  aguardandoAutorizacaoCurta: 'Aguardando autorização...',
  lerDadosDoMac: (nome: string) =>
    `${nome} lê os dados diretamente do seu Mac. Confirme que o app está instalado e que o Alfred recebeu acesso total ao disco nas Configurações do Sistema.`,
  configuracoesDoSistema: 'Configurações do Sistema',
  caminhoAcessoTotal: 'Privacidade e Segurança → Acesso Total ao Disco → ative o Alfred',
  passo: (numero: number) => `Passo ${numero}`,
  abrir: 'Abrir',
  somenteLeitura: 'Acesso somente leitura · Nenhum dado sai do seu dispositivo',

  // Painel de sincronização (IngestDashboard)
  sincronizacaoConcluida: 'Sincronização concluída',
  sincronizandoDados: 'Sincronizando seus dados...',
  indexados: (itens: number, fontes: number) =>
    `${itens === 1 ? '1 item indexado' : `${itens} itens indexados`} de ${
      fontes === 1 ? '1 fonte' : `${fontes} fontes`
    }.`,
  sincronizacaoDemora: 'Isso pode levar alguns minutos, dependendo do volume de dados.',
  comecarAUsar: 'Começar a usar →',
  sincronizacaoSegundoPlano: 'A sincronização continua em segundo plano',
  itens: (quantidade: number) => (quantidade === 1 ? '1 item' : `${quantidade} itens`),
  iniciando: 'Iniciando...',
  pausado: 'Pausado',
  erro: 'Erro',
} as const;
