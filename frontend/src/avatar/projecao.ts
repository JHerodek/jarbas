import type { Vertice } from './malha';

export interface PontoTela {
  x: number;
  y: number;
  /** Profundidade para escurecer as arestas de trás. */
  profundidade: number;
}

/** Gira em torno do eixo vertical e projeta em ortogonal para a tela. */
export function projetar(
  vertices: readonly Vertice[],
  angulo: number,
  largura: number,
  altura: number,
): PontoTela[] {
  const cos = Math.cos(angulo);
  const sen = Math.sin(angulo);
  const escala = Math.min(largura, altura) * 0.36;
  return vertices.map((v) => {
    const x = v.x * cos + v.z * sen;
    const z = -v.x * sen + v.z * cos;
    return {
      x: largura / 2 + x * escala,
      y: altura / 2 + v.y * escala,
      profundidade: (z + 1) / 2,
    };
  });
}
