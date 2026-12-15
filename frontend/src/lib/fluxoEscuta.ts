import type { EstadoEscuta } from './escutaStore';

export interface DependenciasDoFluxo {
  chamarPeloNome: (wav: Blob) => Promise<{ chamou: boolean; comando: string }>;
  transcrever: (wav: Blob) => Promise<string>;
  entregar: (texto: string) => void;
  mudarEstado: (estado: EstadoEscuta) => void;
}

/**
 * Decide o que fazer com um trecho de fala (FU-T27).
 * `aguardandoComando` é true depois de o usuário dizer só "Alfred". Devolve o novo valor.
 * O texto de quem não chamou o Alfred nunca chega aqui: o servidor o descarta.
 */
export async function tratarTrecho(
  wav: Blob,
  aguardandoComando: boolean,
  dep: DependenciasDoFluxo,
): Promise<boolean> {
  dep.mudarEstado('processando');
  try {
    if (aguardandoComando) {
      const texto = (await dep.transcrever(wav)).trim();
      dep.mudarEstado('ouvindo');
      if (texto) dep.entregar(texto);
      return false;
    }
    const resposta = await dep.chamarPeloNome(wav);
    if (!resposta.chamou) {
      dep.mudarEstado('ouvindo');
      return false;
    }
    if (resposta.comando) {
      dep.mudarEstado('ouvindo');
      dep.entregar(resposta.comando);
      return false;
    }
    dep.mudarEstado('chamado');
    return true;
  } catch {
    dep.mudarEstado('ouvindo');
    return false;
  }
}
