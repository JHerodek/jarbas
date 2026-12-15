import { describe, expect, it } from 'vitest';
import { formatarDiagnostico } from './diagnostico';

describe('formatarDiagnostico', () => {
  it('marca OK, FALHOU e OPCIONAL, uma linha por verificação', () => {
    const texto = formatarDiagnostico([
      { id: 'a', titulo: 'Conexão', ok: true, detalhe: 'tudo certo.' },
      { id: 'b', titulo: 'Chave', ok: false, detalhe: 'recusada.' },
      { id: 'c', titulo: 'Foundry', ok: null, detalhe: 'não encontrado.' },
    ]);

    expect(texto.split('\n')).toEqual([
      '[OK] Conexão: tudo certo.',
      '[FALHOU] Chave: recusada.',
      '[OPCIONAL] Foundry: não encontrado.',
    ]);
  });
});
