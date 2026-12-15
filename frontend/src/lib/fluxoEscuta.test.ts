import { describe, expect, it, vi } from 'vitest';
import { tratarTrecho, type DependenciasDoFluxo } from './fluxoEscuta';

const wav = new Blob(['x']);

function deps(resposta: { chamou: boolean; comando: string }, texto = ''): DependenciasDoFluxo {
  return {
    chamarPeloNome: vi.fn().mockResolvedValue(resposta),
    transcrever: vi.fn().mockResolvedValue(texto),
    entregar: vi.fn(),
    mudarEstado: vi.fn(),
  };
}

describe('tratarTrecho', () => {
  it('ignora fala sem o nome', async () => {
    const d = deps({ chamou: false, comando: '' });
    expect(await tratarTrecho(wav, false, d)).toBe(false);
    expect(d.entregar).not.toHaveBeenCalled();
  });

  it('entrega o pedido dito na mesma frase', async () => {
    const d = deps({ chamou: true, comando: 'que horas são?' });
    expect(await tratarTrecho(wav, false, d)).toBe(false);
    expect(d.entregar).toHaveBeenCalledWith('que horas são?');
  });

  it('só o nome: passa a aguardar o comando', async () => {
    const d = deps({ chamou: true, comando: '' });
    expect(await tratarTrecho(wav, false, d)).toBe(true);
    expect(d.mudarEstado).toHaveBeenLastCalledWith('chamado');
    expect(d.entregar).not.toHaveBeenCalled();
  });

  it('aguardando: o trecho seguinte é o comando', async () => {
    const d = deps({ chamou: false, comando: '' }, 'abre o relatório');
    expect(await tratarTrecho(wav, true, d)).toBe(false);
    expect(d.chamarPeloNome).not.toHaveBeenCalled();
    expect(d.entregar).toHaveBeenCalledWith('abre o relatório');
  });

  it('falha do servidor volta a escutar sem entregar nada', async () => {
    const d = deps({ chamou: false, comando: '' });
    d.chamarPeloNome = vi.fn().mockRejectedValue(new Error('x'));
    expect(await tratarTrecho(wav, false, d)).toBe(false);
    expect(d.entregar).not.toHaveBeenCalled();
    expect(d.mudarEstado).toHaveBeenLastCalledWith('ouvindo');
  });
});
