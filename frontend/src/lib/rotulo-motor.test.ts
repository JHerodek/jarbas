import { describe, expect, it } from 'vitest';
import { alfredChat } from '../i18n/pt-BR/alfred-chat';
import { rotuloDoMotor, telemetriaDoMotor } from './rotulo-motor';

describe('rotuloDoMotor', () => {
  it('mostra Gemini (online) com aviso de privacidade quando a nuvem respondeu', () => {
    const rotulo = rotuloDoMotor('nuvem');
    expect(rotulo.texto).toBe('Gemini (online)');
    expect(rotulo.aviso).toBe(alfredChat.motor.aviso);
    expect(rotulo.aviso).toContain('Gemini gratuito pode usar os dados');
  });

  it('mostra Local (offline) sem aviso quando o Foundry respondeu', () => {
    expect(rotuloDoMotor('foundry')).toEqual({ texto: 'Local (offline)' });
  });

  it('devolve o próprio nome quando o motor é desconhecido', () => {
    expect(rotuloDoMotor('outro')).toEqual({ texto: 'outro' });
  });

  it('telemetriaDoMotor leva o rótulo e o aviso da nuvem para a mensagem', () => {
    expect(telemetriaDoMotor('nuvem')).toEqual({
      engine: 'Gemini (online)',
      aviso: alfredChat.motor.aviso,
    });
    expect(telemetriaDoMotor('foundry')).toEqual({ engine: 'Local (offline)', aviso: undefined });
  });
});
