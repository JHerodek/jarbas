/** Malha wireframe de uma cabeça humana low-poly. Pura: sem DOM, testável no Node. */

export interface Vertice {
  x: number;
  y: number;
  z: number;
  /** Vértices da região da boca se abrem quando o Alfred fala. */
  boca: boolean;
  /** Vértice de destaque em âmbar, sobre a malha ciano. */
  destaque: boolean;
}

export interface Malha {
  vertices: Vertice[];
  arestas: [number, number][];
}

const ANEIS = 12;
const SEGMENTOS = 16;

/** Gera uma cabeça como elipsoide em anéis e meridianos, com a face voltada para +z. */
export function gerarMalhaCabeca(): Malha {
  const vertices: Vertice[] = [];
  for (let a = 0; a <= ANEIS; a++) {
    const phi = (Math.PI * a) / ANEIS; // 0 no topo, π no queixo
    for (let s = 0; s < SEGMENTOS; s++) {
      const theta = (2 * Math.PI * s) / SEGMENTOS;
      const x = 0.78 * Math.sin(phi) * Math.cos(theta);
      const y = -1.0 * Math.cos(phi);
      const z = 0.9 * Math.sin(phi) * Math.sin(theta);
      // Região da boca: parte da frente, abaixo do nariz.
      const boca = y < -0.25 && y > -0.75 && z > 0.35;
      // Poucos vértices âmbar, espalhados de forma determinística.
      const destaque = (a * 7 + s * 3) % 17 === 0;
      vertices.push({ x, y, z, boca, destaque });
    }
  }

  const arestas: [number, number][] = [];
  for (let a = 0; a <= ANEIS; a++) {
    for (let s = 0; s < SEGMENTOS; s++) {
      const atual = a * SEGMENTOS + s;
      arestas.push([atual, a * SEGMENTOS + ((s + 1) % SEGMENTOS)]);
      if (a < ANEIS) arestas.push([atual, (a + 1) * SEGMENTOS + s]);
    }
  }
  return { vertices, arestas };
}

/** Mantém `mouthOpen` no intervalo 0 a 1. Valores não numéricos viram 0. */
export function clampBoca(valor: number): number {
  if (!Number.isFinite(valor)) return 0;
  return Math.min(1, Math.max(0, valor));
}

/** Devolve novas posições: os vértices da boca descem conforme `mouthOpen`. */
export function deslocarBoca(malha: Malha, mouthOpen: number): Vertice[] {
  const abertura = clampBoca(mouthOpen);
  return malha.vertices.map((v) =>
    v.boca ? { ...v, y: v.y - abertura * 0.18, z: v.z + abertura * 0.04 } : v,
  );
}
