import { describe, expect, it } from 'vitest';
import { SegmentadorDeFala, reduzirTaxa } from './segmentador';

const TAXA = 1000;
const quadro = (valor: number, n = 100) => new Float32Array(n).fill(valor); // 0,1 s

function alimentar(seg: SegmentadorDeFala, valor: number, quadros: number) {
  const saidas: Float32Array[] = [];
  for (let i = 0; i < quadros; i += 1) {
    const s = seg.alimentar(quadro(valor));
    if (s) saidas.push(s);
  }
  return saidas;
}

describe('SegmentadorDeFala', () => {
  it('não emite nada para silêncio', () => {
    const seg = new SegmentadorDeFala({ taxa: TAXA });
    expect(alimentar(seg, 0, 100)).toHaveLength(0);
  });

  it('emite um trecho quando a fala termina em silêncio, com pré-rolagem', () => {
    const seg = new SegmentadorDeFala({ taxa: TAXA });
    alimentar(seg, 0, 10); // silêncio antes
    const a = alimentar(seg, 0.1, 10); // 1 s de fala
    const b = alimentar(seg, 0, 9); // 0,9 s de silêncio encerra
    expect(a).toHaveLength(0);
    expect(b).toHaveLength(1);
    // pré-rolagem 0,3 s + fala 1 s + silêncio 0,8 s
    expect(b[0].length).toBeGreaterThanOrEqual(1000 + 700);
    expect(seg.emFala).toBe(false);
  });

  it('descarta ruído curto', () => {
    const seg = new SegmentadorDeFala({ taxa: TAXA });
    alimentar(seg, 0.1, 1); // 0,1 s
    expect(alimentar(seg, 0, 9)).toHaveLength(0);
  });

  it('corta no teto de duração', () => {
    const seg = new SegmentadorDeFala({ taxa: TAXA, maximo: 2 });
    expect(alimentar(seg, 0.1, 25)).toHaveLength(1);
  });

  it('reiniciar descarta o trecho em andamento', () => {
    const seg = new SegmentadorDeFala({ taxa: TAXA });
    alimentar(seg, 0.1, 5);
    seg.reiniciar();
    expect(seg.emFala).toBe(false);
    expect(alimentar(seg, 0, 9)).toHaveLength(0);
  });
});

describe('reduzirTaxa', () => {
  it('reduz pela razão das taxas', () => {
    expect(reduzirTaxa(new Float32Array(480), 48000, 16000)).toHaveLength(160);
  });
});
