/** Textos do motor OpenAI por chave de API (FU-T17). Todos em pt-BR. */
export const openai = {
  secao: 'OpenAI (chave de API)',
  opcaoMotor: 'OpenAI (API paga, cobrada à parte da assinatura do ChatGPT)',
  explicacao:
    'Use uma chave de API da OpenAI como motor. A API é cobrada à parte da assinatura do ChatGPT, pelo que você usar.',
  privacidade:
    'A chave fica só neste computador. O que você pede ao Alfred é enviado à OpenAI quando este motor está ativo.',
  campo: 'Chave da OpenAI',
  salvar: 'Salvar chave',
  remover: 'Remover chave',
  semChave: 'Nenhuma chave guardada.',
  comChave: (mascarada: string) => `Chave guardada: ${mascarada}.`,
  doAmbiente: (mascarada: string) =>
    `Chave vinda da variável de ambiente OPENAI_API_KEY: ${mascarada}.`,
  erroGenerico: 'Não consegui falar com o Alfred. Tente de novo.',
  modelo: 'Modelo',
  modeloAjuda: 'A lista vem da sua conta. A escolha vale na próxima vez que o Alfred abrir.',
  carregarModelos: 'Ver modelos da conta',
  modeloSalvo: 'Modelo salvo. Vale na próxima vez que o Alfred abrir.',
  falhaModelos: 'Não consegui listar os modelos da conta.',
  motorAviso: 'Para usar a chave no chat, escolha "OpenAI" em Motor e reinicie o Alfred.',
} as const;
