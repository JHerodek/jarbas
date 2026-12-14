import { alfredChat } from '../i18n/pt-BR/alfred-chat';

export interface RotuloMotor {
  /** Nome mostrado na resposta, como "Gemini (online)" ou "Local (offline)". */
  texto: string;
  /** Aviso de privacidade; só existe quando o motor é a nuvem (Gemini gratuito). */
  aviso?: string;
}

/** Telemetria da mensagem para o motor que respondeu (rótulo e aviso, se houver). */
export function telemetriaDoMotor(motor: string): { engine: string; aviso?: string } {
  const rotulo = rotuloDoMotor(motor);
  return { engine: rotulo.texto, aviso: rotulo.aviso };
}

/** Converte o nome do motor que respondeu (`nuvem` ou `foundry`) no rótulo da interface. */
export function rotuloDoMotor(motor: string): RotuloMotor {
  if (motor === 'nuvem') {
    return { texto: alfredChat.motor.nuvem, aviso: alfredChat.motor.aviso };
  }
  if (motor === 'foundry') {
    return { texto: alfredChat.motor.local };
  }
  return { texto: motor };
}
