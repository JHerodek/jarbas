// Textos das telas de configuração (SettingsPage, InferenceSourceSetup, SettingsPanel).
export const configuracoes = {
  // Cabeçalho e geral
  titulo: 'Configurações',
  salvo: 'Salvo',
  descricaoPagina: 'Preferências do app: aparência, padrões do modelo, atalhos de teclado e dados.',
  configSalvas: 'Configurações salvas',

  // Aparência
  secaoAparencia: 'Aparência',
  tema: 'Tema',
  temaDescricao: 'Escolha a aparência do Alfred',
  temaClaro: 'Claro',
  temaEscuro: 'Escuro',
  temaSistema: 'Sistema',
  tamanhoFonte: 'Tamanho da fonte',
  fontePequena: 'Pequena',
  fontePadrao: 'Padrão',
  fonteGrande: 'Grande',
  fusoHorario: 'Fuso horário',
  fusoHorarioDescricao: (agora: string, deslocamento: string) =>
    `Datas e horários nas respostas usam este fuso. Agora: ${agora} (${deslocamento})`,
  fusoAutomatico: (fusoDoDispositivo: string) => `Automático (${fusoDoDispositivo})`,

  // Conexão
  secaoConexao: 'Conexão',
  statusServidor: 'Status do servidor',
  naoConectado: 'Não conectado',
  conectado: 'Conectado',
  desconectado: 'Desconectado',
  verificando: 'Verificando…',
  urlApi: 'URL da API',
  urlApiDescricao: 'Preencha só se o backend rodar em outra porta ou host',
  chaveApi: 'Chave de API',
  chaveApiDescricao: 'Obrigatória só se o servidor foi iniciado com uma chave de API',

  // Origem da inferência (Configurações)
  secaoOrigemInferencia: 'Origem da inferência',
  origem: 'Origem',
  origemDescricao: 'Onde o app executa os modelos. Vale após reiniciar.',
  origemOllama: 'Ollama incluído (padrão)',
  origemPersonalizada: 'Servidor personalizado compatível com OpenAI',
  urlServidor: 'URL do servidor',
  exemploLmStudio: 'ex.: LM Studio: http://localhost:1234/v1',
  modelo: 'Modelo',
  modeloDescricao: 'ID do modelo servido pelo seu endereço',
  tipoServidor: 'Tipo de servidor',
  tipoServidorDescricao: 'Motor compatível com OpenAI',
  chaveApiOpcional: 'Chave de API (opcional)',
  chaveApiOpcionalDescricao: 'Só se o seu servidor exigir uma',
  deixeEmBranco: 'deixe em branco se não houver',
  salvarOrigem: 'Salvar origem da inferência',
  origemSalva: 'Salvo. Reinicie o app para aplicar.',
  origemFalhou: 'Não foi possível salvar.',

  // Modelos
  secaoModelos: 'Modelos',
  modelosLocais: 'Modelos locais (Ollama)',
  modelosLocaisDescricao: 'Modelos disponíveis para inferência local',
  nenhumModeloCarregado: 'Nenhum modelo carregado',
  ollamaPullAntes: 'Rode ',
  ollamaPullComando: 'ollama pull <nome-do-modelo>',
  ollamaPullDepois: ' no terminal para adicionar mais modelos',
  provedoresNuvem: 'Provedores em nuvem',
  provedoresNuvemDescricao: 'Ponto verde indica que a chave de API está configurada',

  // Chaves de API
  secaoChavesApi: 'Chaves de API',
  descModelosGpt: 'GPT-4, GPT-3.5 etc.',
  descModelosClaude: 'Modelos Claude',
  descModelosGemini: 'Modelos Gemini',
  descRoteamento: 'Roteamento de vários provedores',
  descAtlas: 'Modelos roteados pelo Atlas Cloud',
  placeholderChaveAtlas: 'Chave de API do Atlas Cloud',
  salvaArmazenamentoSeguro: 'Salva no armazenamento seguro',
  salvaServidorLocal: 'Salva pelo servidor local',
  remover: 'Remover',
  salvoCurto: 'Salvo',
  falhaSalvarChave: 'Não foi possível salvar a chave de API',
  falhaRemoverChave: 'Não foi possível remover a chave de API',

  // Ferramentas
  secaoFerramentas: 'Ferramentas',
  buscaWeb: 'Busca na web',
  buscaWebDescricao: 'Chave do Tavily para a ferramenta de busca na web',

  // Memória
  secaoMemoria: 'Memória',
  statusMemoria: 'Status da memória',
  verificandoBackendMemoria: 'Verificando o backend de memória…',
  memoriaNaoConfigurada: 'Não configurada',
  memoriaDescNaoConfigurada: 'A memória não está configurada',
  backendEntradas: (backend: string | undefined, entradas: number | undefined) =>
    `Backend ${backend} — ${entradas} entradas`,
  entradas: (quantidade: number) => `${quantidade} entradas`,
  indisponivel: 'Indisponível',
  memoriaErroBackend: 'Não foi possível acessar o backend de memória',
  tentarStatusMemoria: 'Tentar de novo o status do backend de memória',
  memoriaUsarContexto: 'Usar contexto de memória',
  memoriaUsarContextoDescricao: 'Inserir automaticamente memórias relevantes nas conversas',
  memoriaBackend: 'Backend de memória',
  memoriaBackendDescricao: 'Qual motor de busca usar',
  memoriaResultados: 'Resultados a inserir',
  memoriaRelevanciaMinima: 'Relevância mínima',
  memoriaTokensContexto: 'Máximo de tokens de contexto',

  // Padrões do modelo
  secaoPadroesModelo: 'Padrões do modelo',
  temperatura: 'Temperatura',
  maxTokens: 'Máximo de tokens',

  // Voz
  secaoVoz: 'Voz',
  falaParaTexto: 'Fala para texto',
  falaParaTextoDescricao: 'Ativar a entrada pelo microfone para ditar por voz',
  textoParaFala: 'Texto para fala',
  textoParaFalaDescricao: 'Mostrar botão para ouvir as respostas do assistente',
  falarAutomaticamente: 'Falar as respostas automaticamente',
  falarAutomaticamenteDescricao: 'Ler em voz alta cada resposta assim que terminar',
  vozFalada: 'Voz falada',
  vozFaladaDescricao: 'Backend e voz usados nas respostas faladas',
  statusBackend: 'Status do backend',
  statusBackendDescricao: 'Requer Whisper, Deepgram ou outro backend de fala',
  disponivel: 'Disponível',
  naoConfiguradoMasc: 'Não configurado',
  configureBackendFala: 'Configure um backend de fala para usar a entrada por voz. Veja a',
  documentacao: 'documentação',
  paraDetalhes: 'para detalhes.',

  // Dados
  secaoDados: 'Dados',
  conversas: 'Conversas',
  conversasArmazenadas: (quantidade: number) => `${quantidade} armazenadas localmente`,
  exportar: 'Exportar',
  importar: 'Importar',
  apagarTodosDados: 'Apagar todos os dados',
  apagarTodosDadosDescricao: 'Excluir todas as conversas permanentemente',
  apagar: 'Apagar',
  cliqueParaConfirmar: 'Clique de novo para confirmar',

  // Atualizações
  secaoAtualizacoes: 'Atualizações',
  atualizacaoAutomatica: 'Atualização automática',
  atualizacaoAutomaticaDescricao: 'Verificar novas versões do app automaticamente a cada 30 minutos',
  verificarAtualizacoes: 'Verificar atualizações',
  verificarAtualizacoesDescricao: 'Verificar agora se há uma nova versão',
  atualizacaoDisponivel: 'Atualização disponível — veja o aviso acima',
  jaAtualizado: 'Já está atualizado',
  verificarAgora: 'Verificar agora',

  // Sobre (créditos do OpenJarvis)
  secaoSobre: 'Sobre',
  sobreTitulo: 'Alfred',
  sobreTexto: 'Construído sobre o OpenJarvis: abstrações de programação para IA no dispositivo.',
  sobreCreditos: 'Parte da Intelligence Per Watt, uma iniciativa de pesquisa da Stanford SAIL.',
  siteDoProjeto: 'Site do projeto',
  documentacaoProjeto: 'Documentação',

  // Painel de configurações simplificado (Desktop/SettingsPanel)
  intervaloAtualizacao: 'Intervalo de atualização automática',
  segundos: (quantidade: number) => (quantidade === 1 ? '1 segundo' : `${quantidade} segundos`),

  // Origem da inferência (tela de configuração inicial)
  escolhaOrigem: 'Escolha a origem da inferência',
  nadaInstaladoAteConfirmar: 'Nada é instalado, iniciado ou baixado até você confirmar uma escolha.',
  ollamaLocal: 'Ollama local',
  ollamaLocalDescricao:
    'Roda modelos neste computador. Exige uma confirmação separada antes de o Ollama iniciar ou de um modelo ser baixado.',
  servidorCompativel: 'Servidor compatível com OpenAI',
  servidorCompativelDescricao:
    'Conecta-se ao LM Studio, vLLM, SGLang, llama.cpp, MLX ou outro endereço compatível. O Ollama fica desligado.',
  parandoConfiguracao: 'Parando a configuração…',
  mudarOrigemInferencia: 'Mudar a origem da inferência',
  permitirConfiguracaoLocal: 'Permitir a configuração de modelos locais?',
  permitirConfiguracaoLocalTexto:
    'O Alfred vai iniciar o Ollama e pode baixar um modelo escolhido para este computador. Downloads de modelos podem usar vários gigabytes de espaço em disco e de dados da rede.',
  voltarDeixaOllamaParado: 'Voltar deixa o Ollama parado e não salva esta escolha.',
  usarOllamaContinuar: 'Usar Ollama e continuar',
  iniciandoConfiguracaoLocal: 'Iniciando a configuração local…',
  conecteSeuServidor: 'Conecte seu servidor',
  conecteServidorAviso:
    'O Alfred só se conecta depois que você enviar este formulário. O Ollama não será iniciado nem baixará modelos.',
  rotuloIdModelo: 'ID do modelo',
  rotuloChaveApiOpcional: 'Chave de API (opcional)',
  salvarEConectar: 'Salvar e conectar',
  conectando: 'Conectando…',
} as const;
