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
  // A malha ocupa cerca de 1,4 de largura por 2,35 de altura (cabeça, pescoço e ombros).
  const escala = Math.min(largura / 1.6, altura / 2.45);
  return vertices.map((v) => {
    const x = v.x * cos + v.z * sen;
    const z = -v.x * sen + v.z * cos;
    return {
      x: largura / 2 + x * escala,
      y: altura / 2 + (v.y - 0.16) * escala,
      profundidade: (z + 1) / 2,
    };
  });
}
