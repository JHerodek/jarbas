/** Textos da tela de configurações do Alfred (F6-T04). Todos em pt-BR. */
/** Cartão do chat quando falta a chave do Gemini (FU-T03). */
export const faltaChave = {
  titulo: 'Falta a chave do Gemini',
  explicacao:
    'O Alfred usa o Gemini como motor principal e ainda não tem a chave. Ela é gratuita: entre no Google AI Studio com sua conta Google, clique em "Create API key" e copie o texto gerado.',
  linkTexto: 'Abrir o Google AI Studio',
  linkUrl: 'https://aistudio.google.com/apikey',
  botao: 'Colocar a chave',
  privacidade: 'A chave fica só neste computador.',
};

export const configuracoesAlfred = {
  titulo: 'Configurações do Alfred',
  carregando: 'Carregando configurações…',
  erroCarregar: 'Não consegui carregar as configurações. Tente de novo.',
  secoes: {
    motor: 'Motor',
    chave: 'Chave do Gemini',
    onedrive: 'Pasta do OneDrive',
    integracoes: 'Integrações',
    microsoft365: 'Microsoft 365',
    whatsapp: 'WhatsApp',
    voz: 'Voz',
    diagnostico: 'Diagnóstico',
  },
  diagnostico: {
    ajuda:
      'Testa neste computador a conexão com o Google, a chave, o Foundry Local, o navegador e o WhatsApp. Leva até 30 segundos.',
    testar: 'Testar agora',
    testando: 'Testando…',
    copiar: 'Copiar resultado',
    copiado: 'Copiado',
    ok: 'OK',
    falhou: 'FALHOU',
    opcional: 'OPCIONAL',
    falhaGeral: 'Não consegui rodar o diagnóstico. Reinicie o Alfred e tente de novo.',
    ajudaLog:
      'Se algo não funcionar, baixe o log e envie junto. Chaves e o nome do usuário saem ocultos.',
    baixarLog: 'Baixar log',
    copiarLog: 'Copiar log',
    logBaixado: 'Log baixado.',
    logCopiado: 'Log copiado.',
    logFalhou: 'Não consegui ler o log. Reinicie o Alfred e tente de novo.',
  },
  voz: {
    ditar: 'Ditar pelo microfone',
    falar: 'Falar as respostas',
    ajuda:
      'O microfone precisa de permissão em Configurações do Windows > Privacidade > Microfone.',
  },
  motor: {
    gemini: 'Gemini (nuvem, plano gratuito)',
    foundry: 'Foundry Local (offline)',
    principal:
      'Motor principal: o Alfred tenta primeiro este motor. Se ele falhar, usa o outro como reserva.',
    reinicio: 'Motor salvo. Vale na próxima vez que o Alfred abrir.',
    aviso:
      'O Gemini gratuito pode usar o que você envia para melhorar produtos. O Alfred mostra qual motor respondeu.',
  },
  chave: {
    campo: 'Chave do Gemini',
    ajuda: 'Guardada só neste computador. Nunca é mostrada inteira.',
    salvar: 'Salvar chave',
    guardada: 'Chave guardada:',
    semChave: 'Nenhuma chave guardada.',
    doAmbiente:
      'A variável GEMINI_API_KEY deste computador tem prioridade sobre a chave guardada aqui.',
    reiniciar: 'Reinicie o Alfred para usar a nova chave.',
  },
  onedrive: {
    campo: 'Caminho da pasta do OneDrive',
    ajuda: 'Use o caminho completo, por exemplo C:\\Users\\voce\\OneDrive\\Documentos.',
    salvar: 'Salvar pasta',
    semPasta: 'Nenhuma pasta escolhida.',
  },
  integracoes: {
    outlook_web: 'Outlook Web (e-mails e agenda)',
    teams_web: 'Teams Web (conversas)',
    whatsapp_baileys: 'WhatsApp',
    onedrive_folder: 'Pasta do OneDrive (documentos)',
    ligada: 'Ligada',
    desligada: 'Desligada',
  },
  microsoft365: {
    texto: 'O login no Microsoft 365 fica na aba Microsoft 365.',
    titulo: 'Microsoft 365',
    ligar: 'Ligue o que o Alfred pode ler. Sem isso, e-mails, agenda e Teams ficam desligados.',
    intro:
      'Entre uma vez com a conta da Microsoft para o Alfred ler o Outlook e o Teams. A senha é digitada só na janela da Microsoft.',
    entrar: 'Entrar no Microsoft 365',
    aguardando:
      'Digite sua senha só na janela da Microsoft. O Alfred não guarda a senha; só a sessão de login fica salva neste computador.',
    conectado: 'Conta do Microsoft 365 conectada.',
    erro: 'Não consegui conectar ao Microsoft 365. Tente entrar de novo.',
  },
  whatsapp: {
    texto: 'O pareamento do WhatsApp fica na aba WhatsApp.',
  },
  salvo: 'Salvo.',
  falhaSalvar: 'Não consegui salvar. Tente de novo.',
} as const;
