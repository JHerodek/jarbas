import { describe, expect, it } from 'vitest';
import { codificarWav, mixarMono } from './wav';

const texto = (bytes: Uint8Array, inicio: number, tamanho: number) =>
  String.fromCharCode(...bytes.slice(inicio, inicio + tamanho));

describe('codificarWav', () => {
  it('escreve cabeçalho RIFF/WAVE de PCM 16 bits mono na taxa pedida', async () => {
    const blob = codificarWav(new Float32Array([0, 0.5, -0.5, 1]), 16000);
    const bytes = new Uint8Array(await blob.arrayBuffer());
    const dados = new DataView(bytes.buffer);

    expect(blob.type).toBe('audio/wav');
    expect(texto(bytes, 0, 4)).toBe('RIFF');
    expect(texto(bytes, 8, 4)).toBe('WAVE');
    expect(dados.getUint16(20, true)).toBe(1); // PCM
    expect(dados.getUint16(22, true)).toBe(1); // mono
    expect(dados.getUint32(24, true)).toBe(16000);
    expect(dados.getUint16(34, true)).toBe(16);
    expect(dados.getUint32(40, true)).toBe(8); // 4 amostras de 2 bytes
    expect(bytes.byteLength).toBe(44 + 8);
  });

  it('converte amostras em inteiros de 16 bits e limita o que passa de 1', async () => {
    const blob = codificarWav(new Float32Array([1, -1, 2, 0]), 8000);
    const dados = new DataView(await blob.arrayBuffer());

    expect(dados.getInt16(44, true)).toBe(0x7fff);
    expect(dados.getInt16(46, true)).toBe(-0x8000);
    expect(dados.getInt16(48, true)).toBe(0x7fff);
    expect(dados.getInt16(50, true)).toBe(0);
  });
});

describe('mixarMono', () => {
  it('faz a média dos canais', () => {
    const buffer = {
      numberOfChannels: 2,
      length: 2,
      getChannelData: (canal: number) =>
        canal === 0 ? new Float32Array([1, 0]) : new Float32Array([0, 0.5]),
    };

    expect(Array.from(mixarMono(buffer))).toEqual([0.5, 0.25]);
  });
});
