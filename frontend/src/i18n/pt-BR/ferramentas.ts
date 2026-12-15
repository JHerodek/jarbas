// Textos da tela de Ferramentas e da página de Agentes do Alfred.
export const ferramentas = {
  titulo: 'Ferramentas',
  descricao:
    'Tudo o que o Alfred pode fazer. A lista é fechada: nenhum motor cria ferramenta nova. Quem usa as ferramentas é o chat; esta tela só mostra o que existe.',
  carregando: 'Carregando ferramentas…',
  erro: 'Não foi possível carregar as ferramentas.',
  tentarDeNovo: 'Tentar de novo',
  vazio: 'Nenhuma ferramenta disponível.',
  grupos: {
    leitura: {
      titulo: 'Só leem e resumem',
      dica: 'Rodam direto, sem confirmação, porque não mudam nada fora do Alfred.',
    },
    local: {
      titulo: 'Agem só no seu computador',
      dica: 'Bloquear a tela, encerrar a chamada do Teams e abrir programas: rodam direto, sem confirmação, e não enviam nada para fora.',
    },
    externa: {
      titulo: 'Agem fora do Alfred',
      dica: 'O Alfred só propõe: nada acontece sem a sua confirmação na tela.',
    },
  },
  pedeConfirmacao: 'Pede confirmação',
  semConfirmacao: 'Sem confirmação',
  integracaoLigada: 'Integração ligada',
  integracaoDesligada: 'Integração desligada',
  semIntegracao: 'Não precisa de integração',
  ligarEmConfiguracoes: 'Ligar em Configurações',
  integracoes: {
    outlook_web: 'Outlook Web',
    teams_web: 'Teams Web',
    onedrive_folder: 'Pasta do OneDrive',
    whatsapp_baileys: 'WhatsApp',
  },
} as const;

export const agentes = {
  titulo: 'Agentes',
  descricao: 'O Alfred trabalha sozinho por aqui, no horário que você marcar.',
} as const;
