import { SegmentadorDeFala, reduzirTaxa } from './segmentador';
import { codificarWav } from './wav';

const TAXA_WHISPER = 16000;

/**
 * Microfone aberto em escuta contínua (FU-T27). Só entrega trechos com fala, já em WAV 16 kHz.
 * O áudio fica em memória: não é gravado em disco. `parar()` sempre solta o microfone.
 */
export class EscutaPorNome {
  private stream: MediaStream | null = null;
  private contexto: AudioContext | null = null;
  private processador: ScriptProcessorNode | null = null;
  private segmentador: SegmentadorDeFala | null = null;
  private pausada = false;

  constructor(private readonly aoTrecho: (wav: Blob) => void) {}

  get ativa(): boolean {
    return this.stream !== null;
  }

  async iniciar(): Promise<void> {
    if (this.stream) return;
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true },
    });
    const contexto = new AudioContext();
    this.stream = stream;
    this.contexto = contexto;
    const taxa = contexto.sampleRate;
    const segmentador = new SegmentadorDeFala({ taxa });
    this.segmentador = segmentador;
    const fonte = contexto.createMediaStreamSource(stream);
    const processador = contexto.createScriptProcessor(4096, 1, 1);
    this.processador = processador;
    processador.onaudioprocess = (evento) => {
      if (this.pausada) return;
      // O buffer é reaproveitado pelo navegador: copia antes de guardar.
      const frame = new Float32Array(evento.inputBuffer.getChannelData(0));
      const trecho = segmentador.alimentar(frame);
      if (trecho)
        this.aoTrecho(codificarWav(reduzirTaxa(trecho, taxa, TAXA_WHISPER), TAXA_WHISPER));
    };
    const mudo = contexto.createGain();
    mudo.gain.value = 0;
    fonte.connect(processador);
    processador.connect(mudo);
    mudo.connect(contexto.destination);
  }

  /** Pausa enquanto o Alfred fala, para ele não se chamar com a própria voz. */
  pausar(pausada: boolean): void {
    this.pausada = pausada;
    if (pausada) this.segmentador?.reiniciar();
  }

  parar(): void {
    if (this.processador) this.processador.onaudioprocess = null;
    this.processador?.disconnect();
    this.processador = null;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    void this.contexto?.close();
    this.contexto = null;
    this.segmentador = null;
  }
}
