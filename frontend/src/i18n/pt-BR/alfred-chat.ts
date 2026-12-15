/** Textos do chat do Alfred com ferramentas e cartões de confirmação (F7-T02). Todos em pt-BR. */
export const alfredChat = {
  cartao: {
    titulo: 'O Alfred quer:',
    confirmar: 'Confirmar',
    recusar: 'Recusar',
    decidindo: 'Enviando…',
  },
  falhaEnvio: 'Não consegui falar com o Alfred agora. Tente de novo.',
  tentarDeNovo: 'Tentar de novo',
  fecharErro: 'Fechar',
  falhaDecisao: 'Não consegui registrar sua decisão. Tente de novo.',
  naoDeuCerto: (motivo: string) => `Não deu certo: ${motivo}.`,
  abrirClaude: 'Abrir Claude',
  abrirClaudeFalha: 'Não consegui abrir o Claude. Tente de novo.',
  motor: {
    nuvem: 'Gemini (online)',
    local: 'Local (offline)',
    aviso:
      'O Gemini gratuito pode usar os dados enviados para melhorar produtos. Só o trecho necessário é enviado.',
  },
};
