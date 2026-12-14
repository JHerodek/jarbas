import { describe, expect, it } from 'vitest';
import { clampBoca, deslocarBoca, gerarMalhaCabeca } from './malha';
import { configuracaoDoEstado, ESTADOS_AVATAR } from './estados';
import { projetar } from './projecao';

describe('malha da cabeça', () => {
  it('tem vértices, arestas e uma região da boca', () => {
    const malha = gerarMalhaCabeca();
    expect(malha.vertices.length).toBeGreaterThan(100);
    expect(malha.arestas.length).toBeGreaterThan(malha.vertices.filter((v) => !v.curva).length);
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
        // y cresce para baixo na tela: a boca abre descendo.
        expect(aberta[i].y).toBeGreaterThan(v.y);
      } else {
        expect(aberta[i]).toEqual(v);
      }
    });
  });
});

describe('geometria do rosto', () => {
  const malha = gerarMalhaCabeca();

  it('é simétrica: para cada vértice há o espelho em x', () => {
    for (const v of malha.vertices) {
      const espelho = malha.vertices.find(
        (u) => Math.abs(u.x + v.x) < 1e-9 && Math.abs(u.y - v.y) < 1e-9,
      );
      expect(espelho).toBeDefined();
    }
  });

  it('o ponto mais à frente é a ponta do nariz, no eixo e na altura do meio do rosto', () => {
    const ponta = malha.vertices.reduce((m, v) => (v.z > m.z ? v : m));
    expect(Math.abs(ponta.x)).toBeLessThan(0.06);
    expect(ponta.y).toBeGreaterThan(-0.15);
    expect(ponta.y).toBeLessThan(0.1);
  });

  it('as orelhas ficam atrás do plano do rosto', () => {
    const orelha = malha.vertices.filter((v) => Math.abs(v.x) > 0.5 && v.y > -0.4 && v.y < 0.1);
    expect(orelha.length).toBeGreaterThan(0);
    expect(Math.min(...orelha.map((v) => v.z))).toBeLessThan(0);
  });

  it('a boca fica abaixo do nariz e acima do queixo', () => {
    const boca = malha.cavidadeBoca.map((k) => malha.vertices[k].y);
    expect(boca.length).toBeGreaterThanOrEqual(6);
    const media = boca.reduce((t, y) => t + y, 0) / boca.length;
    expect(media).toBeGreaterThan(0);
    expect(media).toBeLessThan(0.3);
  });

  it('tem arestas fortes válidas e todas as arestas apontam para vértices existentes', () => {
    expect(malha.contornos.length).toBeGreaterThan(40);
    for (const [a, b] of malha.arestas) {
      expect(malha.vertices[a]).toBeDefined();
      expect(malha.vertices[b]).toBeDefined();
    }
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
