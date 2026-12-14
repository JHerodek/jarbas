/**
 * Malha wireframe do Alfred, extraída da imagem de referência (`docs/design/referencia-avatar.png`):
 * os nós (posição, cor) e as arestas (com a intensidade do brilho) vêm de `nosReferencia.ts`, gerado
 * por detecção na própria imagem. O desenho é simétrico: o arquivo traz a metade direita e o lado
 * esquerdo é o espelho. Coordenadas: x para a direita, y para baixo, face voltada para +z.
 * Pura: sem DOM, testável no Node.
 */
import { ARESTAS_REFERENCIA, BOCA_REFERENCIA, CURVAS_REFERENCIA, NOS_REFERENCIA } from './nosReferencia';

export interface Vertice {
  x: number;
  y: number;
  z: number;
  /** Vértices que descem com o maxilar quando a boca abre (`peso` diz quanto). */
  boca: boolean;
  /** Fração do deslocamento da boca que este vértice acompanha (0 a 1). */
  peso: number;
  /** Vértice de destaque em âmbar. */
  destaque: boolean;
  /** Pálpebra superior: desce quando o avatar pisca. */
  palpebra: boolean;
  /** Ponto de uma curva: só dá forma ao traço, sem nó desenhado. */
  curva?: boolean;
}

/** Um traço desenhado como curva suave pelos vértices `ids`. */
export interface Traco {
  ids: number[];
  fechado: boolean;
  ambar: boolean;
  fino: boolean;
  angular: boolean;
}

export interface Malha {
  vertices: Vertice[];
  /** Todas as arestas da malha. */
  arestas: [number, number][];
  /** Arestas fortes (as de brilho mais intenso na imagem), também presentes em `arestas`. */
  contornos: [number, number][];
  /** Curvas suaves. A malha extraída não usa; fica para extensões. */
  tracos: Traco[];
  /** Contorno da cavidade da boca, em ordem, para preencher quando a boca abre. */
  cavidadeBoca: number[];
  /** Vértices do centro das íris (a imagem não tem íris marcadas). */
  iris: number[];
  /** Vértices dos botões (a imagem não tem). */
  botoes: number[];
}

const ABERTURA_MAXIMA = 0.1;
/** Intensidade mínima (da extração) para uma aresta contar como traço forte. */
const LIMITE_FORTE = 62;

/** Profundidade (z, para a frente), para a cabeça parecer 3D. */
function profundidade(x: number, y: number): number {
  if (y > 0.5) return -0.05 + 0.08 * Math.max(0, 1 - Math.abs(x) / 0.7); // pescoço e ombros
  const r = Math.hypot(x / 0.48, (y + 0.28) / 0.78);
  let z = 0.32 * Math.sqrt(Math.max(0, 1 - r * r));
  z += 0.26 * Math.exp(-((x / 0.09) ** 2) - (((y + 0.03) / 0.18) ** 2)); // nariz
  z += 0.03 * Math.exp(-((x / 0.15) ** 2) - (((y - 0.1) / 0.06) ** 2)); // lábios
  if (Math.abs(x) > 0.48 && y > -0.4 && y < 0.1) z = -0.06; // orelhas
  return z;
}

/** Gera a malha, com a face voltada para +z. */
export function gerarMalhaCabeca(): Malha {
  const vertices: Vertice[] = [];
  // índice do vértice de cada nó e lado: chave `${nó}:${lado}`
  const indice = new Map<string, number>();
  NOS_REFERENCIA.forEach(([x, y, ambar, peso], k) => {
    const adicionar = (lado: number, xx: number) => {
      indice.set(`${k}:${lado}`, vertices.length);
      vertices.push({
        x: xx,
        y,
        z: profundidade(xx, y),
        boca: peso > 0,
        peso,
        destaque: ambar,
        palpebra: false,
      });
    };
    if (x === 0) adicionar(0, 0);
    else {
      adicionar(1, x);
      adicionar(-1, -x);
    }
  });
  const i = (no: number, lado: number) => {
    const achado = indice.get(`${no}:${lado}`);
    if (achado === undefined) throw new Error(`Nó inexistente: ${no}:${lado}`);
    return achado;
  };

  const arestas: [number, number][] = [];
  const contornos: [number, number][] = [];
  const vistos = new Set<string>();
  for (const [a, sa, b, sb, forca] of ARESTAS_REFERENCIA) {
    const u = i(a, sa);
    const v = i(b, sb);
    const chave = u < v ? `${u}-${v}` : `${v}-${u}`;
    if (vistos.has(chave)) continue;
    vistos.add(chave);
    arestas.push([u, v]);
    if (forca >= LIMITE_FORTE) contornos.push([u, v]);
  }
  const cavidadeBoca = BOCA_REFERENCIA.map(([no, lado]) => i(no, lado));

  // Curvas finas (olhos, sobrancelhas, nariz, lábios, orelhas): um traço suave por lado.
  const tracos: Traco[] = [];
  for (const curva of CURVAS_REFERENCIA) {
    for (const lado of [1, -1]) {
      const ids: number[] = [];
      for (const [x, y, peso] of curva) {
        const xx = lado * x;
        // pontos no eixo são compartilhados pelos dois lados
        ids.push(vertices.length);
        vertices.push({ x: xx, y, z: profundidade(xx, y), boca: peso > 0, peso, destaque: false, palpebra: false, curva: true });
      }
      tracos.push({ ids, fechado: false, ambar: false, fino: false, angular: false });
      if (curva.every(([x]) => x === 0)) break;
    }
  }
  return { vertices, arestas, contornos, tracos, cavidadeBoca, iris: [], botoes: [] };
}

/** Mantém `mouthOpen` no intervalo 0 a 1. Valores não numéricos viram 0. */
export function clampBoca(valor: number): number {
  if (!Number.isFinite(valor)) return 0;
  return Math.min(1, Math.max(0, valor));
}

/** Devolve novas posições: lábio inferior, queixo e mandíbula descem conforme `mouthOpen` e o peso de cada um. */
export function deslocarBoca(malha: Malha, mouthOpen: number): Vertice[] {
  const abertura = clampBoca(mouthOpen);
  return malha.vertices.map((v) =>
    v.boca
      ? { ...v, y: v.y + abertura * v.peso * ABERTURA_MAXIMA, z: v.z + abertura * v.peso * 0.02 }
      : v,
  );
}

/** Desce as pálpebras superiores (`fechamento` de 0 a 1) para o avatar piscar. A malha extraída não marca pálpebras. */
export function piscar(vertices: readonly Vertice[], fechamento: number): Vertice[] {
  const f = clampBoca(fechamento);
  return vertices.map((v) => (v.palpebra && f > 0 ? { ...v, y: v.y + f * 0.03 } : v));
}
