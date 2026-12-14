import { lerBoca, suavizarBoca } from './lipsync';

/**
 * Liga a amplitude de um elemento de áudio à boca do avatar (F7-T07).
 * Um AnalyserNode lê o som que está tocando; a cada quadro, `aoMudar` recebe a abertura (0 a 1).
 * Sem Web Audio (ambiente de teste), não faz nada e a boca fica fechada.
 * Devolve a função que para a leitura, fecha a boca e libera o contexto de áudio.
 */
export function iniciarBocaDoAudio(
  elemento: HTMLAudioElement,
  aoMudar: (abertura: number) => void,
): () => void {
  if (typeof AudioContext === 'undefined') return () => aoMudar(0);

  let contexto: AudioContext;
  try {
    contexto = new AudioContext();
    const analisador = contexto.createAnalyser();
    analisador.fftSize = 512;
    contexto.createMediaElementSource(elemento).connect(analisador);
    analisador.connect(contexto.destination);

    const buffer = new Uint8Array(analisador.fftSize);
    let atual = 0;
    let quadro = 0;
    let ativo = true;
    const passo = () => {
      if (!ativo) return;
      atual = suavizarBoca(atual, lerBoca(analisador, buffer));
      aoMudar(atual);
      quadro = requestAnimationFrame(passo);
    };
    quadro = requestAnimationFrame(passo);

    return () => {
      ativo = false;
      cancelAnimationFrame(quadro);
      aoMudar(0);
      void contexto.close();
    };
  } catch {
    return () => aoMudar(0);
  }
}
