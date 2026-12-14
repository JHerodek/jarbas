// Textos da tela de fontes de dados (DataSourcesPage), do catálogo de conectores
// (types/connectors.ts) e das mensagens de erro de lib/connectors-api.ts que chegam à tela.
// Rótulos de telas de terceiros (Slack, Google, Notion, Azure, Dropbox, Meta, SendBlue, ngrok)
// ficam em inglês entre aspas, como aparecem no site deles.
export const fontes = {
  // Página
  titulo: 'Fontes de dados, canais e memória',
  descricaoPagina:
    'Conecte seus dados pessoais para o assistente pesquisar em tudo e configure canais de mensagem para conversar pelo celular.',
  abaFontes: 'Fontes de dados',
  abaCanais: 'Canais de mensagem',
  abaMemoria: 'Memória',
  preparandoAssistente: 'Preparando seu assistente…',

  // Formulário de conexão em linha
  conectar: 'Conectar',

  // Feeds, OAuth e token genéricos
  feedsInstrucao: 'Adicione uma URL de feed RSS ou Atom por linha.',
  salvarFeeds: 'Salvar feeds',
  conectando: 'Conectando…',
  lerDoDispositivo: (nome: string) =>
    `${nome} lê dados diretamente deste dispositivo. Conceda o acesso se for solicitado e depois conecte.`,
  conectarNome: (nome: string) => `Conectar ${nome}`,
  informeTokenApi: (nome: string) => `Informe seu token de API do ${nome}.`,
  tokenApiNome: (nome: string) => `Token de API do ${nome}`,
  chaveApiOpenWeather: 'Chave de API do OpenWeather',
  cidadePais: 'Cidade, país (por exemplo: Boston,US)',
  credenciaisOauthConfiguradas: (provedor: string) =>
    `As credenciais do app OAuth já estão configuradas. Continue direto para o login no ${provedor}.`,
  continuarCom: (nome: string) => `Continuar com ${nome}`,
  configuracaoNecessaria: 'CONFIGURAÇÃO NECESSÁRIA',
  abrirPainelDesenvolvedor: 'Abrir painel de desenvolvedor →',
  colarClientOAuth: 'Cole o Client ID e o Client Secret do app que você criou acima.',

  // Enviar arquivo ou colar texto
  abaColarTexto: 'Colar texto',
  abaEnviarArquivos: 'Enviar arquivos',
  tituloOpcional: 'Título (opcional)',
  colarTextoAqui: 'Cole seu texto aqui…',
  adicionando: 'Adicionando…',
  adicionarBaseConhecimento: 'Adicionar à base de conhecimento',
  enviando: 'Enviando…',
  enviarEIndexar: 'Enviar e indexar',
  enviarOuColarDescricao:
    'Cole texto ou envie arquivos (.txt, .md, .pdf, .docx, .csv) para adicioná-los à sua base de conhecimento.',
  trechosAdicionadosBase: (trechos: number) =>
    `${trechos} ${trechos === 1 ? 'trecho adicionado' : 'trechos adicionados'} à base de conhecimento`,
  trechosAdicionadosArquivos: (trechos: number, arquivos: number) =>
    `${trechos} ${trechos === 1 ? 'trecho adicionado' : 'trechos adicionados'} de ${arquivos} ${arquivos === 1 ? 'arquivo' : 'arquivos'}`,
  falhaEnvio: 'Não foi possível enviar.',
  falhaEnvioStatus: (status: number) => `Não foi possível enviar (status ${status}).`,

  // Gmail avançado
  ocultarAvancado: 'Ocultar avançado',
  avancadoGoogleOauth: 'Avançado: conectar com OAuth do Google',
  gmailAvancadoIntro:
    'Para desenvolvedores com um projeto existente no Google Cloud. Ative a API do Gmail e crie um cliente OAuth do tipo Aplicativo para computador em',
  gmailAvancadoLink: 'Credenciais do Google Cloud →',
  gmailAvancadoFim: 'depois cole o Client ID e o Client Secret abaixo.',

  // Tempo e status de sincronização
  agoraMesmo: 'agora mesmo',
  menosDeUmMinuto: 'há menos de 1 min',
  haMinutos: (m: number) => `há ${m} min`,
  haHoras: (h: number) => `há ${h} h`,
  haDias: (d: number) => `há ${d} ${d === 1 ? 'dia' : 'dias'}`,
  ultimosDias: 'últimos dias',
  ultimoMes: 'último mês',
  ultimos3Meses: 'últimos 3 meses',
  ultimoAno: 'último ano',
  ultimosAnos: (anos: number) => `últimos ${anos} anos`,
  montandoBase: 'montando a base',
  aindaIndexando: 'Ainda indexando…',
  totalIndexado: (total: string, unidade: string) => `Total indexado: ${total} ${unidade}`,
  ultimaSincronizacao: (tempo: string) => `Última sincronização ${tempo}`,
  tudoIndexado: 'tudo indexado',
  pesquisaDisponivel: 'Pesquisa aprofundada já disponível · os resultados melhoram conforme mais conteúdo é indexado',
  sincronizadoNada: 'Sincronizado — nada encontrado até agora',
  conectadoNaoSincronizado: 'Conectado — ainda não sincronizado',
  sincronizarDeNovo: 'Sincronizar de novo',
  sincronizando: 'Sincronizando…',
  sincronizarAgora: 'Sincronizar agora',
  tentandoDeNovo: 'Tentando de novo…',
  tentarSincronizarDeNovo: 'Tentar sincronizar de novo',
  erroPrefixo: (mensagem: string) => `Erro: ${mensagem}`,
  desconexaoPendente: 'Desconexão pendente — aguardando a sincronização em andamento parar.',
  dadosSeraoApagados: 'Os dados indexados serão apagados antes de a fonte ser desconectada.',
  dicaSlackConvidar: 'Dica: convide o bot para os canais com /invite @Alfred e sincronize de novo',
  falhaSincronizacao: 'Não foi possível sincronizar.',
  falhaSincronizacaoStatus: (status: number) => `Falha na sincronização: status ${status}`,

  // Lista de fontes
  naoConectado: 'Não conectado',
  carregandoFontes: 'Carregando fontes…',
  conectadas: (quantidade: number) => `Conectadas · ${quantidade}`,
  disponiveis: (quantidade: number) => `Disponíveis · ${quantidade}`,
  desconectando: 'Desconectando…',
  limpando: 'Limpando…',
  concluirDesconexao: 'Concluir desconexão',
  falhaDesconectar: 'Não foi possível desconectar',
  falhaDesconectarMsg: (mensagem: string) => `Não foi possível desconectar: ${mensagem}`,
  falhaConectar: 'Não foi possível conectar',
  etapaConectando: 'Conectando…',
  etapaAbrindoLogin: 'Abrindo o login do provedor…',
  etapaConectado: 'Conectado! Iniciando sincronização…',
  etapaAutenticando: 'Autenticando…',
  etapaAguardandoConexao: 'Aguardando a conexão…',
  etapaSincronizando: 'Sincronizando dados…',
  credenciaisInvalidasGmail:
    'Credenciais inválidas — use uma senha de app de 16 caracteres, não a sua senha comum do Gmail.',
  adicionar: '+ Adicionar',
  fechar: '× Fechar',
  etapaNumero: (n: number) => `ETAPA ${n}`,
  abrir: 'Abrir',
  ajudaProblemas: 'Está com problemas?',
  autorizacaoExpirou: 'A autorização expirou. Tente de novo.',
  falhaListarFontes: (status: number) => `Não foi possível listar as fontes: status ${status}`,
  falhaConectarFonte: (id: string, status: number) => `Não foi possível conectar ${id}: status ${status}`,
  falhaDesconectarFonte: (id: string, status: number) => `Não foi possível desconectar ${id}: status ${status}`,

  // Canais de mensagem
  ativo: 'Ativo',
  remover: 'Remover',
  configurar: 'Configurar',
  webhookRegistrado: 'Webhook: registrado',
  webhookNaoRegistrado: 'Webhook: não registrado',
  ativoTexto: (telefone: string) => `Ativo — envie mensagem para ${telefone} para conversar`,
  seuNumero: 'seu número',
  imessageSms: 'iMessage + SMS',
  imessageSmsSendBlue: 'iMessage + SMS (SendBlue)',
  imessageSmsDescricao: 'Permita que as pessoas mandem mensagem para o seu assistente de qualquer celular',
  sendBlueTitulo1: 'Obter as chaves de API do SendBlue',
  sendBlueTexto1: 'O SendBlue permite que seu assistente envie e receba iMessages e SMS. Você precisa de uma conta e de credenciais de API.',
  sendBlueConta: '1. Crie uma conta em sendblue.co →',
  sendBlueCredenciais: '2. Acesse a página de credenciais de API →',
  sendBlueCopie: 'Copie a "API Key" e o "API Secret" da página de credenciais e cole abaixo.',
  sendBlueTitulo2: 'Informe seu número de telefone',
  sendBlueTexto2: 'Qual número o SendBlue deve usar? É o número para onde as pessoas vão mandar mensagem para falar com o seu assistente.',
  sendBlueTitulo3: 'Configurar o webhook (túnel ngrok)',
  sendBlueTexto3: 'O SendBlue precisa de uma URL pública para enviar as mensagens recebidas ao seu servidor local. Use o ngrok para criar um túnel.',
  sendBluePasso1: 'Abra um terminal e rode:',
  sendBluePasso2: 'Copie a URL de encaminhamento https:// (ex.: https://abc123.ngrok.io)',
  sendBluePasso3: 'Cole abaixo e clique em "Registrar webhook".',
  registrandoWebhook: 'Registrando…',
  webhookRegistradoOk: 'Registrado!',
  registrarWebhook: 'Registrar webhook',
  webhookSucesso: 'Webhook registrado! As mensagens recebidas serão encaminhadas ao seu assistente.',
  webhookFalhou: 'Não foi possível registrar o webhook. Confira a URL do ngrok e as credenciais do SendBlue.',
  semNgrokAntes: 'Não tem o ngrok?',
  baixarGratis: 'Baixe grátis',
  semNgrokDepois: '. Você também pode pular esta etapa e registrar o webhook depois.',
  proximo: 'Próximo',
  conectarSendBlue: 'Conectar',
  falhaConexao: 'Não foi possível conectar',
  slackDescricao: 'Converse com seu assistente por DM em qualquer workspace do Slack',
  slackConectado: 'Conectado ao Slack',
  slackComoUsar: 'Abra o Slack e mande DM para @Alfred para conversar com seu assistente.',
  slackPasso1:
    '1. Acesse api.slack.com/apps → clique em "Create New App" → escolha "From an app manifest"',
  slackPasso2:
    '2. Escolha seu workspace. Quando pedir o formato do manifesto, escolha JSON. Depois cole o manifesto abaixo (clique em "Copy" para copiar):',
  slackPasso3:
    '3. Clique em "Next" → revise o resumo → clique em "Create". Depois vá em "Install App" no menu lateral → clique em "Install to Workspace" → clique em "Allow"',
  slackPasso4:
    '4. No menu lateral, clique em "OAuth & Permissions". Copie o "Bot User OAuth Token" (começa com xoxb-...)',
  slackPasso5:
    '5. No menu lateral, clique em "Basic Information" → role até "App-Level Tokens" → clique em "Generate Token and Scopes" → dê o nome "socket" → clique em "Add Scope" → escolha "connections:write" → clique em "Generate" → copie o token (começa com xapp-...)',
  slackPasso6:
    '6. (Opcional) Ainda em "Basic Information", role até "Display Information" → envie o logo do Alfred como ícone do app',
  slackPasso7: '7. Cole os dois tokens abaixo e clique em Conectar',
  slackRotuloBot: 'Token do bot',
  slackRotuloApp: 'Token do app',

  // Memória (aba)
  backendMemoria: 'Backend de memória',
  falhaConexaoMemoria: 'Não foi possível acessar o backend de memória',
  tentarStatusMemoria: 'Tentar de novo o status do backend de memória',
  buscarNaMemoria: 'Buscar na memória',
  oQueProcura: 'O que você procura?',
  buscando: 'Buscando…',
  nenhumaMemoria: 'Nenhuma memória encontrada',
  correspondencia: (percentual: string) => `${percentual}% de correspondência`,
  indexarPasta: 'Indexar pasta',
  indexarPastaDescricao: 'Leia uma pasta e indexe todos os arquivos compatíveis na memória.',
  procurar: 'Procurar',
  indexar: 'Indexar',
  indexandoArquivos: 'Indexando arquivos…',
  trechosIndexados: (trechos: number) => `${trechos} ${trechos === 1 ? 'trecho indexado' : 'trechos indexados'}`,
  falhaIndexar: 'Não foi possível indexar.',
  selecioneParaIndexar: 'Escolha a pasta para indexar',
  salvarTexto: 'Salvar texto',
  salvarTextoDescricao: 'Cole qualquer texto para adicioná-lo direto à sua memória.',
  colarConteudo: 'Cole ou digite o conteúdo aqui…',
  salvando: 'Salvando…',
  salvarMemoria: 'Salvar',
  salvoComSucesso: 'Salvo com sucesso',
  falhaSalvarMemoria: 'Não foi possível salvar.',
  chunksLabel: (total: string, quantidade: number) => `${total} ${quantidade === 1 ? 'trecho' : 'trechos'}`,
  indexado: 'indexados',

  // Catálogo (types/connectors.ts)
  catalogo: {
    enviarOuColar: {
      nome: 'Enviar ou colar',
      descricao: 'Cole texto ou envie documentos',
      unidade: 'documentos',
    },
    gmail: {
      descricao: 'Mensagens e conversas de e-mail',
      unidade: 'e-mails',
      passo1:
        'Ative a verificação em duas etapas e gere uma senha de app de 16 caracteres (Mail / Other / "Alfred"). Cole abaixo; espaços são aceitos. Use a senha de app, não a sua senha comum do Gmail.',
      linkPasso1: 'Como obter uma senha de app →',
      dica1: 'Não vê as Senhas de app? Antes, confira se a verificação em duas etapas está ativa.',
      dica2: 'Usa o Google Workspace? Talvez o administrador precise liberar as Senhas de app para a sua organização.',
      senhaDeApp: 'Senha de app (xxxx xxxx xxxx xxxx)',
    },
    imap: {
      nome: 'E-mail (IMAP)',
      descricao: 'Qualquer caixa de e-mail IMAP',
      unidade: 'e-mails',
      passo1:
        'Gere uma senha de app com seu provedor de e-mail (o IMAP precisa estar ativado) e informe seu endereço e a senha de app. Provedores conhecidos são detectados automaticamente; use as configurações de servidor opcionais para os demais.',
      dica1: 'A maioria dos provedores exige senha de app, não a senha normal.',
      dica2: 'Use TLS para TLS implícito (geralmente porta 993) ou STARTTLS (geralmente porta 143).',
      dica3:
        'Por segurança, endereços de servidor privados, de loopback, link-local ou que não sejam públicos são recusados.',
      senhaDeApp: 'Senha de app',
      servidorOpcional: 'Servidor IMAP (opcional; detectado automaticamente)',
      portaOpcional: 'Porta (opcional; 993 ou 143)',
      segurancaConexao: 'Segurança da conexão',
      tls: 'TLS (geralmente porta 993)',
      starttls: 'STARTTLS (geralmente porta 143)',
    },
    slack: {
      descricao: 'Lê mensagens de todos os canais, canais privados, DMs e DMs em grupo a que você tem acesso',
      unidade: 'mensagens',
      passo1:
        'Acesse api.slack.com/apps e clique em "Create New App" → escolha "From scratch". Dê o nome "Alfred" e escolha seu workspace',
      linkPasso1: 'Abrir Slack Apps',
      passo2:
        'No menu lateral, clique em "OAuth & Permissions". Role até "User Token Scopes" (NÃO "Bot Token Scopes"). Clique em "Add an OAuth Scope" e adicione CADA um destes escopos, um por vez:',
      passo4:
        'No menu lateral, clique em "Install App" → clique em "Install to Workspace" → clique em "Allow". Depois copie o "User OAuth Token" que aparece (começa com xoxp-, NÃO xoxb-)',
      passo5:
        'Cole o token de usuário abaixo. A sincronização indexa todos os canais, canais privados, DMs e DMs em grupo a que você tem acesso. Não precisa convidar ninguém para os canais',
      passo6:
        '(Opcional) Defina o ícone do app: no menu lateral, clique em "Basic Information" → role até "Display Information" → envie o logo do Alfred',
      linkPasso6: 'Baixar ícone',
    },
    notion: {
      descricao: 'Páginas e bancos de dados',
      unidade: 'páginas',
      passo1:
        'Acesse notion.so/profile/integrations e clique em "+ New integration". Dê o nome "Alfred", escolha seu workspace e clique em Submit',
      linkPasso1: 'Abrir integrações do Notion',
      passo2: 'Copie o "Internal Integration Secret" (começa com ntn_) e cole abaixo',
      passo3:
        'Para compartilhar TODAS as suas páginas de uma vez: abra qualquer página de primeiro nível → clique em "..." (canto superior direito) → "Connections" → "Add connections" → busque "Alfred" e clique nele. Isso compartilha a página e todas as subpáginas. Repita para cada página de primeiro nível, ou compartilhe o workspace inteiro fazendo isso em cada página raiz',
      passo4:
        'Dica: se você tem uma única página de primeiro nível que contém tudo, compartilhar só essa página já compartilha automaticamente todas as subpáginas',
    },
    granola: {
      descricao: 'Notas de reunião com IA',
      unidade: 'notas de reunião',
      passo1:
        'Abra o app desktop do Granola. Clique no ícone de engrenagem (Configurações) no canto inferior esquerdo e depois em "API"',
      passo2: 'Clique em "Generate API Key" (ou copie sua chave existente). Cole a chave abaixo',
    },
    imessage: {
      descricao: 'Histórico de mensagens do macOS',
      unidade: 'mensagens',
      passo1:
        'Abra o menu Apple () → System Settings → Privacy & Security (no menu lateral) → role para baixo e clique em "Full Disk Access"',
      passo2:
        'Clique no botão "+" na parte de baixo da lista. Vá em Applications → Utilities → escolha "Terminal.app" (ou iTerm2/Warp, se usar). Se estiver usando o app desktop, adicione também "OpenJarvis.app" a partir de Applications',
      passo3:
        'Ative o botão ao lado de cada app que você adicionou. Feche e reabra o terminal (ou reinicie o Alfred). Os dados do iMessage são detectados automaticamente, sem credenciais',
    },
    obsidian: {
      descricao: 'Cofre de Markdown',
      unidade: 'notas',
      passo1:
        'Encontre o caminho do cofre: abra o Obsidian → clique no nome do cofre no canto inferior esquerdo → "Manage Vaults" → veja o caminho exibido abaixo do nome do cofre. No macOS, geralmente é ~/Documents/MyVault ou ~/Library/Mobile Documents/iCloud~md~obsidian/Documents/MyVault',
      passo2:
        'Como alternativa, abra o Finder e vá até a pasta do cofre (ela contém uma pasta oculta .obsidian). Clique com o botão direito na pasta → "Copy as Pathname" para obter o caminho completo',
      passo3: 'Cole o caminho completo abaixo. O Alfred vai indexar todos os arquivos .md do cofre',
    },
    gdrive: {
      descricao: 'Docs, Planilhas e arquivos',
      unidade: 'arquivos',
      passo1:
        'Acesse o Google Cloud Console → crie um projeto novo (ou selecione um existente). Dê qualquer nome (ex.: "Alfred")',
      linkPasso1: 'Criar projeto',
      passo2:
        'Ative a API do Google Drive: clique no link abaixo, confirme que o seu projeto está selecionado no topo e clique em "Enable"',
      linkPasso2: 'Ativar API do Drive',
      passo3:
        'Crie as credenciais OAuth: vá em Credentials (link abaixo) → "+ Create Credentials" → "OAuth client ID" → Application type: "Web application". Em "Authorized redirect URIs", adicione o callback deste servidor (ex.: http://localhost:1313/v1/connectors/gdrive/oauth/callback, conforme o host e a porta em que o Alfred está rodando) → clique em "Create"',
      linkPasso3: 'Abrir credenciais',
      passo4:
        'Uma janela vai mostrar seu Client ID e Client Secret. Copie os dois e cole abaixo; depois clique em Conectar: uma janela de login do Google abre para concluir a autorização. (Se perder a janela, clique no ícone de download ao lado do cliente OAuth para ver os dados de novo.)',
      idCliente: 'Client ID (ex.: 123456-abc.apps.googleusercontent.com)',
    },
    gcalendar: {
      descricao: 'Eventos e reuniões',
      unidade: 'eventos',
      passo1: 'Acesse o Google Cloud Console → use o mesmo projeto do Google Drive (ou crie um novo)',
      linkPasso1: 'Abrir console',
      passo2: 'Ative a API do Google Calendar: clique no link abaixo, selecione seu projeto e clique em "Enable"',
      linkPasso2: 'Ativar API do Calendar',
      passo3:
        'Vá em Credentials → "+ Create Credentials" → "OAuth client ID" → Application type: "Desktop app" → "Create". Copie o Client ID e o Client Secret',
      linkPasso3: 'Abrir credenciais',
      passo4:
        'Cole o Client ID e o Client Secret abaixo (você pode reutilizar o mesmo cliente OAuth do Google Drive se ativou as duas APIs no mesmo projeto)',
    },
    gcontacts: {
      descricao: 'Pessoas e informações de contato',
      unidade: 'contatos',
      passo1: 'Acesse o Google Cloud Console → use o mesmo projeto do Google Drive (ou crie um novo)',
      linkPasso1: 'Abrir console',
      passo2: 'Ative a People API: clique no link abaixo, selecione seu projeto e clique em "Enable"',
      linkPasso2: 'Ativar People API',
      passo3:
        'Vá em Credentials → "+ Create Credentials" → "OAuth client ID" → Application type: "Desktop app" → "Create". Copie o Client ID e o Client Secret',
      linkPasso3: 'Abrir credenciais',
      passo4: 'Cole o Client ID e o Client Secret abaixo',
    },
    appleNotes: {
      descricao: 'App Notas do macOS',
      unidade: 'notas',
      passo1:
        'Abra o menu Apple () → System Settings → Privacy & Security (no menu lateral) → role para baixo e clique em "Full Disk Access"',
      passo2:
        'Clique no botão "+" na parte de baixo da lista. Vá em Applications → Utilities → escolha "Terminal.app" (ou iTerm2/Warp, se usar). Se estiver usando o app desktop, adicione também "OpenJarvis.app" a partir de Applications',
      passo3:
        'Ative o botão ao lado de cada app que você adicionou. Feche e reabra o terminal (ou reinicie o Alfred). O Apple Notes é detectado automaticamente, sem credenciais',
    },
    appleContacts: {
      descricao: 'App Contatos do macOS',
      unidade: 'contatos',
      passo1:
        'Abra o menu Apple () → System Settings → Privacy & Security (no menu lateral) → role para baixo e clique em "Full Disk Access"',
      passo2:
        'Clique no botão "+" na parte de baixo da lista. Vá em Applications → Utilities → escolha "Terminal.app" (ou iTerm2/Warp, se usar). Se estiver usando o app desktop, adicione também "OpenJarvis.app" a partir de Applications',
      passo3:
        'Ative o botão ao lado de cada app que você adicionou. Feche e reabra o terminal (ou reinicie o Alfred). O Apple Contacts é detectado automaticamente, sem credenciais',
    },
    outlook: {
      descricao: 'E-mail e calendário da Microsoft',
      unidade: 'e-mails',
      passo1:
        'Acesse o Azure Portal → App Registrations → clique em "+ New registration". Dê o nome "Alfred", selecione "Accounts in this organizational directory only" e clique em Register',
      linkPasso1: 'Abrir App Registrations do Azure',
      passo2:
        'No menu lateral, clique em "API Permissions" → "Add a permission" → "Microsoft Graph" → "Delegated permissions" → busque e marque "Mail.Read" → clique em "Add permissions"',
      passo3:
        'No menu lateral, clique em "Certificates & secrets" → "New client secret" → informe uma descrição e a validade → clique em "Add" → copie imediatamente o "Value" (ele não aparece de novo)',
      passo4:
        'Vá em "Overview" no menu lateral e copie o "Application (client) ID". Cole o Client ID e o Client Secret abaixo',
    },
    dropbox: {
      descricao: 'Armazenamento de arquivos na nuvem',
      unidade: 'arquivos',
      passo1:
        'Acesse o Dropbox App Console e clique em "Create app". Escolha "Scoped access" → "Full Dropbox" → dê um nome (ex.: "Alfred") → clique em "Create app"',
      linkPasso1: 'Abrir Dropbox App Console',
      passo2:
        'Clique na aba "Permissions" no topo. Marque "files.metadata.read" e "files.content.read" → clique em "Submit" no final para salvar',
      passo3:
        'Volte à aba "Settings". Em "OAuth 2", localize "Generated access token" e clique em "Generate". Copie o token e cole abaixo',
    },
    whatsapp: {
      descricao: 'Mensagens do WhatsApp (Meta Cloud API)',
      unidade: 'mensagens',
      passo1:
        'Acesse o Meta for Developers → clique em "Create App" → escolha o tipo "Business" → preencha os dados do app e clique em "Create App"',
      linkPasso1: 'Abrir o Portal de Desenvolvedores da Meta',
      passo2:
        'No painel do app, localize "WhatsApp" e clique em "Set up". Siga as instruções para adicionar um número de teste. Vá em "API Setup" e copie o token de acesso temporário',
      passo3:
        'Copie o "Phone Number ID" (exibido na página API Setup) e o token de acesso. Cole os dois abaixo separados por dois-pontos, ex.: 123456789:EAABx...',
    },
  },
} as const;
