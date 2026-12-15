/**
 * Garante que só uma ação assíncrona rode por vez. Um segundo clique durante a primeira
 * é ignorado (devolve false), em vez de criar duas automações ou mandar dois pedidos.
 */
export function criarUmaPorVez(aoMudar: (ocupado: boolean) => void = () => undefined) {
  let ocupado = false;
  return async function executarUmaPorVez(acao: () => Promise<unknown>): Promise<boolean> {
    if (ocupado) return false;
    ocupado = true;
    aoMudar(true);
    try {
      await acao();
    } finally {
      ocupado = false;
      aoMudar(false);
    }
    return true;
  };
}
