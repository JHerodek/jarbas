'use strict';
// Textos do aplicativo desktop que o usuário vê (pt-BR).
module.exports = {
  titulo: 'Alfred',
  bandeja: {
    dica: 'Alfred',
    abrir: 'Abrir o Alfred',
    registro: 'Ver o registro',
    iniciarComWindows: 'Iniciar com o Windows',
    sair: 'Sair',
  },
  erros: {
    servidorNaoSubiu: (log) =>
      `O Alfred não conseguiu iniciar o servidor.\n\nDetalhes no registro:\n${log}`,
    servidorCaiu: (log) =>
      `O servidor do Alfred parou de funcionar.\n\nDetalhes no registro:\n${log}`,
    titulo: 'Alfred não abriu',
  },
};
