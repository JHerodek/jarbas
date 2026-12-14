import { describe, expect, it } from 'vitest';
import { clampBoca, deslocarBoca, gerarMalhaCabeca } from './malha';
import { configuracaoDoEstado, ESTADOS_AVATAR } from './estados';
import { projetar } from './projecao';

describe('malha da cabeça', () => {
  it('tem vértices, arestas e uma região da boca', () => {
    const malha = gerarMalhaCabeca();
    expect(malha.vertices.length).toBeGreaterThan(100);
    expect(malha.arestas.length).toBeGreaterThan(malha.vertices.length);
    expect(malha.vertices.some((v) => v.boca)).toBe(true);
    expect(malha.vertices.some((v) => v.destaque)).toBe(true);
  });

  it('todas as arestas apontam para vértices existentes', () => {
    const malha = gerarMalhaCabeca();
    for (const [a, b] of malha.arestas) {
      expect(malha.vertices[a]).toBeDefined();
      expect(malha.vertices[b]).toBeDefined();
    }
  });
});

describe('mouthOpen', () => {
  it('limita o valor entre 0 e 1 e trata valores inválidos como 0', () => {
    expect(clampBoca(-1)).toBe(0);
    expect(clampBoca(2)).toBe(1);
    expect(clampBoca(0.5)).toBe(0.5);
    expect(clampBoca(Number.NaN)).toBe(0);
  });

  it('altera a geometria só dos vértices da boca', () => {
    const malha = gerarMalhaCabeca();
    const fechada = deslocarBoca(malha, 0);
    const aberta = deslocarBoca(malha, 1);

    expect(fechada).toEqual(malha.vertices);
    malha.vertices.forEach((v, i) => {
      if (v.boca) {
        expect(aberta[i].y).toBeLessThan(v.y);
      } else {
        expect(aberta[i]).toEqual(v);
      }
    });
  });
});

describe('estados do avatar', () => {
  it('tem os quatro estados com configurações distintas', () => {
    expect(ESTADOS_AVATAR).toEqual(['repouso', 'ouvindo', 'pensando', 'falando']);
    const chaves = ESTADOS_AVATAR.map((e) => JSON.stringify(configuracaoDoEstado(e)));
    expect(new Set(chaves).size).toBe(ESTADOS_AVATAR.length);
  });

  it('pensando gira mais rápido que repouso', () => {
    expect(configuracaoDoEstado('pensando').rotacao).toBeGreaterThan(
      configuracaoDoEstado('repouso').rotacao,
    );
  });
});

describe('projeção', () => {
  it('devolve um ponto por vértice, dentro da tela', () => {
    const malha = gerarMalhaCabeca();
    const pontos = projetar(malha.vertices, 0.4, 300, 300);
    expect(pontos).toHaveLength(malha.vertices.length);
    for (const p of pontos) {
      expect(p.x).toBeGreaterThanOrEqual(0);
      expect(p.x).toBeLessThanOrEqual(300);
      expect(p.y).toBeGreaterThanOrEqual(0);
      expect(p.y).toBeLessThanOrEqual(300);
    }
  });
});
