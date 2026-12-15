/** Textos do login com a conta do ChatGPT (FU-T17). Todos em pt-BR. */
export const chatgpt = {
  secao: 'Conta do ChatGPT',
  opcaoMotor: 'ChatGPT (usa o plano da sua conta)',
  explicacao:
    'Entre com a sua conta do ChatGPT para o Alfred usar o seu plano como motor. O Alfred não lê as suas conversas do ChatGPT. O uso é descontado do seu plano e pode ter limites.',
  preview: 'É um recurso em fase de testes da OpenAI (preview): pode mudar ou deixar de funcionar.',
  privacidade:
    'O login fica só neste computador. O que você pede ao Alfred é enviado à OpenAI quando este motor está ativo.',
  entrar: 'Entrar com o ChatGPT',
  entrarDeNovo: 'Entrar de novo',
  sair: 'Sair da conta',
  aguardando: 'Termine o login na aba que abriu no navegador.',
  conectadoComo: (email: string) => `Conectado como ${email}.`,
  conectado: 'Conta do ChatGPT conectada.',
  semLogin: 'Nenhuma conta conectada.',
  erroGenerico: 'Não consegui falar com o Alfred. Tente de novo.',
  modelo: 'Modelo',
  modeloAjuda: 'A lista vem da sua conta. A escolha vale na próxima vez que o Alfred abrir.',
  carregarModelos: 'Ver modelos da conta',
  modeloSalvo: 'Modelo salvo. Vale na próxima vez que o Alfred abrir.',
  falhaModelos: 'Não consegui listar os modelos da conta.',
  motorAviso: 'Para usar a conta no chat, escolha "ChatGPT" em Motor e reinicie o Alfred.',
} as const;
