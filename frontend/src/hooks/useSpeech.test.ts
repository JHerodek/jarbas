import { describe, expect, it } from 'vitest';
import { motivoDoMicrofone } from './useSpeech';
import { voz } from '../i18n/pt-BR/voz';

describe('motivoDoMicrofone', () => {
  it('explica microfone bloqueado, ausente e em uso', () => {
    expect(motivoDoMicrofone(new DOMException('x', 'NotAllowedError'))).toBe(
      voz.microfoneBloqueado,
    );
    expect(motivoDoMicrofone(new DOMException('x', 'NotFoundError'))).toBe(
      voz.microfoneNaoEncontrado,
    );
    expect(motivoDoMicrofone(new DOMException('x', 'NotReadableError'))).toBe(voz.microfoneEmUso);
  });

  it('cai na mensagem genérica para erro desconhecido', () => {
    expect(motivoDoMicrofone(new Error('?'))).toBe(voz.acessoMicrofoneNegado);
    expect(motivoDoMicrofone('texto')).toBe(voz.acessoMicrofoneNegado);
  });
});
