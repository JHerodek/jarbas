import { describe, expect, it } from 'vitest';
import { clampBoca, deslocarBoca, gerarMalhaCabeca, piscar } from './malha';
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
  const mediaY = (f: (v: (typeof malha.vertices)[number]) => boolean) => {
    const l = malha.vertices.filter(f);
    return l.reduce((t, v) => t + v.y, 0) / l.length;
  };

  it('é simétrica: para cada vértice há o espelho em x', () => {
    for (const v of malha.vertices) {
      const espelho = malha.vertices.find(
        (u) => Math.abs(u.x + v.x) < 1e-9 && Math.abs(u.y - v.y) < 1e-9,
      );
      expect(espelho).toBeDefined();
    }
  });

  it('o nariz fica à frente do plano do rosto e as orelhas atrás', () => {
    const ponta = malha.vertices.reduce((m, v) => (v.z > m.z ? v : m));
    expect(Math.abs(ponta.x)).toBeLessThan(0.05);
    expect(ponta.y).toBeGreaterThan(-0.05);
    expect(ponta.y).toBeLessThan(0.1);
    const orelha = malha.vertices.filter((v) => Math.abs(v.x) > 0.5 && v.y > -0.4 && v.y < 0.1);
    expect(Math.min(...orelha.map((v) => v.z))).toBeLessThan(0);
  });

  it('olhos acima do nariz e da boca, e a boca acima do queixo', () => {
    const olhos = mediaY((v) => v.palpebra);
    const boca = mediaY((v) => v.boca && v.peso >= 0.9 && Math.abs(v.x) < 0.2);
    expect(olhos).toBeLessThan(boca);
    expect(boca).toBeLessThan(0.45);
  });

  it('indica cavidade da boca, duas íris e contornos válidos', () => {
    expect(malha.cavidadeBoca.length).toBeGreaterThanOrEqual(6);
    expect(malha.iris).toHaveLength(2);
    expect(malha.contornos.length).toBeGreaterThan(40);
    for (const [a, b] of malha.contornos) {
      expect(malha.vertices[a]).toBeDefined();
      expect(malha.vertices[b]).toBeDefined();
    }
  });

  it('piscar desce só as pálpebras', () => {
    const fechado = piscar(malha.vertices, 1);
    malha.vertices.forEach((v, i) => {
      if (v.palpebra) expect(fechado[i].y).toBeGreaterThan(v.y);
      else expect(fechado[i]).toEqual(v);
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
