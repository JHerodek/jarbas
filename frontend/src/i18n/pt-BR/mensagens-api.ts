// Mensagens de erro lançadas pelas funções de API (lib/api.ts, lib/store.ts e
// components/Desktop/lib/api.ts). Chegam à tela como toasts e avisos.
export const mensagensApi = {
  // Desktop e configuração inicial
  chavesNuvemSoDesktop: 'As chaves de API na nuvem só podem ser salvas no app de desktop.',
  falhaLerStatusChaves: 'Falha ao ler o status das chaves na nuvem.',
  falhaSalvarChave: 'Falha ao salvar a chave na nuvem.',
  backendSoDesktop: 'O backend do desktop só está disponível no app de desktop.',
  falhaIniciarBackend: 'Falha ao iniciar o backend do desktop.',
  recuperacaoSoDesktop: 'A recuperação da configuração de inferência só está disponível no app de desktop.',
  falhaResetarInferencia: 'Falha ao reiniciar a configuração de inferência.',
  falhaLerFonteInferencia: 'Falha ao ler a fonte de inferência.',
  fonteInferenciaSoDesktop: 'A fonte de inferência só pode ser configurada no app de desktop.',
  falhaSalvarFonteInferencia: 'Falha ao salvar a fonte de inferência.',

  // Modelos
  falhaBuscarModelos: (status: number) => `Falha ao buscar os modelos: ${status}`,
  falhaBuscarRecomendacao: 'Falha ao buscar a recomendação.',
  falhaBaixarModelo: 'Falha ao baixar o modelo.',
  falhaBaixarModeloDetalhe: (detalhe: string) => `Falha ao baixar o modelo: ${detalhe}`,
  falhaExcluirModelo: 'Falha ao excluir o modelo.',
  falhaExcluirModeloDetalhe: (detalhe: string) => `Falha ao excluir o modelo: ${detalhe}`,
  modeloDemorouCarregar: 'O modelo demorou demais para carregar (120 s).',
  falhaPreCarregarModelo: (status: number) => `Falha ao pré-carregar o modelo: ${status}`,

  // Economia, servidor e telemetria
  falhaBuscarEconomia: (status: number) => `Falha ao buscar a economia: ${status}`,
  falhaBuscarInfoServidor: (status: number) => `Falha ao buscar as informações do servidor: ${status}`,
  falhaChat: (status: number) => `Não consegui enviar a mensagem (erro ${status}). Tente de novo.`,

  // Voz
  falhaTranscrever: 'Falha na transcrição.',
  falhaTranscreverStatus: (status: number) => `Falha na transcrição: ${status}`,
  falhaSintetizar: 'Falha na síntese de voz.',
  falhaSintetizarStatus: (status: number) => `Falha na síntese de voz: ${status}`,

  // Agentes e conectores
  falhaVerificarSendblue: (status: number) => `Falha na verificação: ${status}`,
  falhaRegistrarWebhook: (status: number) => `Falha ao registrar o webhook: ${status}`,
  falhaMensagemTeste: (status: number) => `Falha ao enviar a mensagem de teste: ${status}`,
  conversaPadraoOverlay: 'Conversa do overlay',

  // Requisições
  urlRequisicaoInvalida: 'URL de requisição inválida.',
  requisicaoForaDoServidor: 'A requisição precisa ficar no servidor configurado.',
  erroHttp: (status: number, textoStatus: string) => `Erro HTTP ${status}: ${textoStatus}`,
  falha: (status: number) => `Falha: ${status}`,

  // Memória
  naoConseguiuConectarApi:
    'Não foi possível conectar à API do Alfred. Verifique o status do servidor e o endereço da API, depois tente de novo.',
  falhaStatusMemoria: 'Falha ao consultar o status da memória',
  comStatusHttp: (detalhe: string, status: number) => `${detalhe} (HTTP ${status})`,
  falhaBuscarMemoria: 'Falha ao buscar na memória.',
  falhaSalvarMemoria: 'Falha ao salvar na memória.',
  falhaIndexarCaminho: 'Falha ao indexar o caminho.',
  falhaConfigMemoria: 'Falha ao buscar a configuração da memória.',
} as const;
