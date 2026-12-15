/**
 * Dono do microfone: abre, grava e, sobretudo, SEMPRE solta. Fica fora do React para
 * que "sair da tela", duplo clique e falha do gravador tenham um só caminho de limpeza.
 */
export class Gravador {
  private stream: MediaStream | null = null;
  private recorder: MediaRecorder | null = null;
  private pedacos: Blob[] = [];
  private abrindo = false;
  private descartado = false;

  constructor(private readonly aoFalhar: () => void = () => undefined) {}

  get gravando(): boolean {
    return this.recorder?.state === 'recording';
  }

  /** Devolve false se ignorou o pedido (já gravando, já abrindo ou descartado). */
  async iniciar(): Promise<boolean> {
    if (this.abrindo || this.gravando || this.descartado) return false;
    this.abrindo = true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      this.stream = stream;
      if (this.descartado) {
        this.soltar();
        return false;
      }
      const recorder = new MediaRecorder(stream);
      this.pedacos = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) this.pedacos.push(e.data);
      };
      recorder.onerror = () => {
        this.soltar();
        this.recorder = null;
        this.aoFalhar();
      };
      recorder.start();
      this.recorder = recorder;
      return true;
    } catch (err) {
      this.soltar();
      this.recorder = null;
      throw err;
    } finally {
      this.abrindo = false;
    }
  }

  /** Para a gravação, solta o microfone e devolve o áudio. */
  parar(): Promise<Blob> {
    return new Promise((resolve, reject) => {
      const recorder = this.recorder;
      if (!recorder || recorder.state !== 'recording') {
        reject(new Error('Not recording'));
        return;
      }
      recorder.onstop = () => {
        const blob = new Blob(this.pedacos, { type: recorder.mimeType || 'audio/webm' });
        this.pedacos = [];
        this.recorder = null;
        this.soltar();
        resolve(blob);
      };
      try {
        recorder.stop();
      } catch (err) {
        this.recorder = null;
        this.soltar();
        reject(err);
      }
    });
  }

  /** Cancela tudo e solta o microfone. Depois disto o gravador não inicia mais. */
  descartar(): void {
    this.descartado = true;
    const recorder = this.recorder;
    this.recorder = null;
    if (recorder) {
      recorder.onstop = null;
      recorder.ondataavailable = null;
      recorder.onerror = null;
      if (recorder.state !== 'inactive') {
        try {
          recorder.stop();
        } catch {
          // já parou
        }
      }
    }
    this.soltar();
  }

  private soltar(): void {
    this.stream?.getTracks().forEach((track) => track.stop());
    this.stream = null;
  }
}
