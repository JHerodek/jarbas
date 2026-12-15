/**
 * Separa trechos de fala do fluxo do microfone por energia (FU-T27).
 * Só trechos com fala saem daqui; o silêncio nunca vira requisição. Lógica pura, sem áudio real.
 */
export interface OpcoesSegmentador {
  taxa: number;
  limiar?: number;
  /** Silêncio (s) que encerra o trecho. */
  silencioFinal?: number;
  /** Áudio (s) guardado antes do início da fala, para não perder a primeira sílaba. */
  preRolagem?: number;
  /** Trechos mais curtos (s) são ruído e descartados. */
  minimo?: number;
  /** Teto (s) de um trecho. */
  maximo?: number;
}

export function energia(frame: Float32Array): number {
  let soma = 0;
  for (let i = 0; i < frame.length; i += 1) soma += frame[i] * frame[i];
  return Math.sqrt(soma / Math.max(1, frame.length));
}

export class SegmentadorDeFala {
  private readonly limiar: number;
  private readonly silencioFinal: number;
  private readonly preRolagem: number;
  private readonly minimo: number;
  private readonly maximo: number;
  private readonly taxa: number;
  private anteriores: Float32Array[] = [];
  private segundosAnteriores = 0;
  private trecho: Float32Array[] = [];
  private segundosTrecho = 0;
  private segundosSilencio = 0;
  private falando = false;

  constructor(opcoes: OpcoesSegmentador) {
    this.taxa = opcoes.taxa;
    this.limiar = opcoes.limiar ?? 0.02;
    this.silencioFinal = opcoes.silencioFinal ?? 0.8;
    this.preRolagem = opcoes.preRolagem ?? 0.3;
    this.minimo = opcoes.minimo ?? 0.3;
    this.maximo = opcoes.maximo ?? 10;
  }

  get emFala(): boolean {
    return this.falando;
  }

  /** Recebe um quadro; devolve o trecho completo quando a fala termina, senão null. */
  alimentar(frame: Float32Array): Float32Array | null {
    const duracao = frame.length / this.taxa;
    const comVoz = energia(frame) >= this.limiar;

    if (!this.falando) {
      if (!comVoz) {
        this.guardarAnterior(frame, duracao);
        return null;
      }
      this.falando = true;
      this.trecho = [...this.anteriores];
      this.segundosTrecho = this.segundosAnteriores;
      this.anteriores = [];
      this.segundosAnteriores = 0;
      this.segundosSilencio = 0;
    }

    this.trecho.push(frame);
    this.segundosTrecho += duracao;
    this.segundosSilencio = comVoz ? 0 : this.segundosSilencio + duracao;

    if (this.segundosSilencio >= this.silencioFinal || this.segundosTrecho >= this.maximo) {
      return this.encerrar();
    }
    return null;
  }

  /** Descarta o trecho em andamento (ex.: o Alfred começou a falar). */
  reiniciar(): void {
    this.anteriores = [];
    this.segundosAnteriores = 0;
    this.trecho = [];
    this.segundosTrecho = 0;
    this.segundosSilencio = 0;
    this.falando = false;
  }

  private encerrar(): Float32Array | null {
    const falaUtil = this.segundosTrecho - this.segundosSilencio;
    const quadros = this.trecho;
    this.reiniciar();
    if (falaUtil < this.minimo) return null;
    const total = quadros.reduce((n, q) => n + q.length, 0);
    const saida = new Float32Array(total);
    let posicao = 0;
    for (const q of quadros) {
      saida.set(q, posicao);
      posicao += q.length;
    }
    return saida;
  }

  private guardarAnterior(frame: Float32Array, duracao: number): void {
    this.anteriores.push(frame);
    this.segundosAnteriores += duracao;
    while (this.segundosAnteriores > this.preRolagem && this.anteriores.length > 1) {
      const velho = this.anteriores.shift();
      if (velho) this.segundosAnteriores -= velho.length / this.taxa;
    }
  }
}

/** Reduz a taxa por média de blocos (suficiente para fala; o Whisper usa 16 kHz). */
export function reduzirTaxa(amostras: Float32Array, de: number, para: number): Float32Array {
  if (para >= de) return amostras;
  const razao = de / para;
  const saida = new Float32Array(Math.floor(amostras.length / razao));
  for (let i = 0; i < saida.length; i += 1) {
    const inicio = Math.floor(i * razao);
    const fim = Math.min(amostras.length, Math.floor((i + 1) * razao));
    let soma = 0;
    for (let j = inicio; j < fim; j += 1) soma += amostras[j];
    saida[i] = soma / Math.max(1, fim - inicio);
  }
  return saida;
}
